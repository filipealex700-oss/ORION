"""Agente que delega no Cerebro legacy (brain.py) - caminho provado com ferramentas."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

# Garante acesso aos modulos legacy
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from ..core.types import AgentConfig, AgentResult, Message, Role, ToolResult
from .base import BaseAgent


class LegacyBrainAgent(BaseAgent):
    """Agente que usa o Cerebro legacy (brain.py) para respostas com ferramentas.

    O Cerebro ja implementa: seleccao dinamica de ferramentas por embeddings,
    formato JSON {fala, acao}, loop de 2 iteracoes, memorias e skills.
    """

    def __init__(self, config: AgentConfig, engine=None, tools=None, cerebro=None):
        super().__init__(config, engine, tools)
        self.cerebro = cerebro

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        if self.cerebro is None:
            # Fallback: resposta simples via engine
            messages = [
                Message(role=Role.SYSTEM, content=self.config.system_prompt or "Es o ORION."),
                *self.conversation.window(10),
                Message(role=Role.USER, content=query),
            ]
            response = await self._call_engine(messages, max_tokens=self.config.max_tokens)
            return Message(role=Role.ASSISTANT, content=response)

        # O Cerebro e sincrono (requests) - corre num executor para nao bloquear
        import asyncio
        loop = asyncio.get_event_loop()
        extra_rota = ""
        if context and context.get("route_hint"):
            extra_rota = str(context["route_hint"])

        fala = await loop.run_in_executor(
            None, self.cerebro.responder, query, None, True, extra_rota, None
        )

        # Regista as ferramentas usadas no trace
        usadas = []
        try:
            usadas = list(self.cerebro.ultimo.get("ferramentas", []) or [])
        except Exception:
            pass

        msg = Message(
            role=Role.ASSISTANT,
            content=fala or "",
            metadata={"tools_used": usadas},
        )
        return msg

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        return ToolResult(
            tool_name="legacy_brain",
            content="O Cerebro legacy gere as ferramentas internamente.",
            success=False,
        )

    async def run(self, query: str, context: Dict[str, Any] = None) -> AgentResult:
        """Run customizado: usa o Cerebro que ja trata de tudo."""
        from ..core.events import EventType, publish_event
        from ..core.types import StepType

        self._running = True
        publish_event(EventType.AGENT_START, {
            "agent": self.name,
            "agent_type": self.agent_type.value,
            "query": query,
        }, source=self.name)

        tools_used = []
        try:
            self.start_trace(query)
            user_msg = Message(role=Role.USER, content=query)
            self._add_to_conversation(user_msg)

            response_msg = await self.think(query, context)
            self._add_to_conversation(response_msg)
            tools_used = response_msg.metadata.get("tools_used", [])

            result = await self.respond(
                response_msg.content or "",
                {"tools_used": tools_used},
            )
            result.tools_used = tools_used

            publish_event(EventType.AGENT_RESPOND, {
                "agent": self.name,
                "response": result.response[:200],
                "tools_used": tools_used,
            }, source=self.name)

            return result
        except Exception as e:
            if self._current_trace:
                self._current_trace.outcome = "failure"
                self._current_trace.metadata["error"] = str(e)
            publish_event(EventType.AGENT_STOP, {
                "agent": self.name,
                "error": str(e),
            }, source=self.name)
            raise
        finally:
            self._running = False
            publish_event(EventType.AGENT_STOP, {
                "agent": self.name,
                "query": query,
            }, source=self.name)


__all__ = ["LegacyBrainAgent"]
