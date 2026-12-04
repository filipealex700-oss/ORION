"""Agente de monitoramento para tarefas continuas."""
from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Dict, Optional

from ..core.types import AgentConfig, Message, Role, ToolResult
from ..core.events import EventType, publish_event
from .base import BaseAgent


class MonitorAgent(BaseAgent):
    """Agente especializado em monitoramento continuo e tarefas agendadas."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION Monitor, um agente especializado em monitoramento.
O teu objetivo e observar, analisar e alertar sobre mudancas e eventos.
Mantem estado entre verificacoes e identifica padroes.
Notifica apenas quando algo importante acontece."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)
        self._monitoring_tasks: Dict[str, asyncio.Task] = {}
        self._last_check: Dict[str, float] = {}
        self._state: Dict[str, Any] = {}

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        if self._is_monitoring_task(query):
            task_id = self._create_monitoring_task(query)
            return Message(
                role=Role.ASSISTANT,
                content=(
                    f"Monitoramento iniciado. ID da tarefa: {task_id}\n"
                    "Vou verificar periodicamente e notificar-te se algo mudar."
                ),
                metadata={"monitoring_task": task_id},
            )

        messages = [
            Message(role=Role.SYSTEM, content=self.config.system_prompt),
            *self.conversation.window(10),
            Message(role=Role.USER, content=query),
        ]

        response = await self._call_engine(
            messages,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )

        return Message(role=Role.ASSISTANT, content=response)

    def _is_monitoring_task(self, query: str) -> bool:
        """Determina se a query e uma tarefa de monitoramento continuo.

        Requer intencao explicita de monitoramento E recorrencia temporal,
        para nao disparar em verificacoes pontuais ("que horas sao").
        """
        q = query.lower()

        recurrence = any(k in q for k in [
            "a cada", "todos os", "todas as", "periodicamente",
            "de minuto a minuto", "de hora a hora", "diariamente",
            "every", "hourly", "daily", "regularmente",
        ])
        intent = any(k in q for k in [
            "monitorar", "vigiar", "acompanhar", "alertar", "notificar",
            "avisar", "monitor", "watch", "notify", "alert",
        ])
        return recurrence and intent

    def _create_monitoring_task(self, query: str) -> str:
        import uuid
        task_id = str(uuid.uuid4())[:8]
        interval = self._extract_interval(query)

        loop = asyncio.get_event_loop()
        task = loop.create_task(self._monitoring_loop(task_id, query, interval))
        self._monitoring_tasks[task_id] = task
        self._last_check[task_id] = time.time()

        return task_id

    def _extract_interval(self, query: str) -> int:
        q = query.lower()
        match = re.search(r"(\d+)\s*(minuto|min|segundo|sec|minute|second)s?", q)
        if match:
            value = int(match.group(1))
            unit = match.group(2)
            if unit.startswith("min") or unit == "minute":
                return value * 60
            return value
        return 300  # 5 minutos por defeito

    async def _monitoring_loop(self, task_id: str, query: str, interval: int) -> None:
        try:
            while self._running and task_id in self._monitoring_tasks:
                await asyncio.sleep(interval)
                if not self._running or task_id not in self._monitoring_tasks:
                    break
                await self._perform_check(task_id, query)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Erro no monitoramento {task_id}: {e}")
        finally:
            self._monitoring_tasks.pop(task_id, None)
            self._last_check.pop(task_id, None)

    async def _perform_check(self, task_id: str, query: str) -> None:
        try:
            prev_state = self._state.get(task_id, {})
            prompt = f"""Verificacao de monitoramento:

Query original: {query}

Estado anterior: {prev_state}

Analisa se houve mudancas significativas. Se sim, descreve o que mudou.
Se nada mudou, responde apenas "SEM MUDANCAS"."""

            messages = [
                Message(role=Role.SYSTEM, content=self.config.system_prompt),
                Message(role=Role.USER, content=prompt),
            ]

            response = await self._call_engine(messages, max_tokens=500, temperature=0.3)

            if "SEM MUDANCAS" not in response.upper():
                await self._notify_change(task_id, query, response)

            self._state[task_id] = {
                "last_check": time.time(),
                "last_response": response[:200],
            }
        except Exception as e:
            print(f"Erro na verificacao {task_id}: {e}")

    async def _notify_change(self, task_id: str, query: str, change_description: str) -> None:
        print(f"[MONITOR] Mudanca detectada na tarefa {task_id}:")
        print(f"  Query: {query}")
        print(f"  Mudanca: {change_description}")

        publish_event(EventType.AGENT_THINK, {
            "agent": self.name,
            "task_id": task_id,
            "change": change_description,
        }, source=self.name)

    def stop_monitoring(self, task_id: str) -> bool:
        if task_id in self._monitoring_tasks:
            self._monitoring_tasks[task_id].cancel()
            return True
        return False

    def get_monitoring_status(self) -> Dict[str, Any]:
        return {
            task_id: {
                "running": not task.done(),
                "last_check": self._last_check.get(task_id, 0),
                "state": self._state.get(task_id, {}),
            }
            for task_id, task in self._monitoring_tasks.items()
        }

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        if action == "start":
            query = params.get("query", "") if params else ""
            task_id = self._create_monitoring_task(query)
            return ToolResult(
                tool_name="monitor",
                content=f"Monitoramento iniciado. ID: {task_id}",
                success=True,
            )
        elif action == "stop":
            task_id = params.get("task_id", "") if params else ""
            success = self.stop_monitoring(task_id)
            return ToolResult(
                tool_name="monitor",
                content=f"Monitoramento {'parado' if success else 'nao encontrado'}",
                success=success,
            )
        elif action == "status":
            return ToolResult(
                tool_name="monitor",
                content=str(self.get_monitoring_status()),
                success=True,
            )

        return ToolResult(
            tool_name="monitor",
            content=f"Acao '{action}' nao suportada",
            success=False,
        )


__all__ = ["MonitorAgent"]
