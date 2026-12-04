"""Agente orquestrador para coordenar multiplos agentes."""
from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List, Optional

from ..core.types import AgentConfig, AgentResult, AgentType, Message, Role, ToolResult
from ..core.registry import get_agent_registry
from .base import BaseAgent


class OrchestratorAgent(BaseAgent):
    """Agente orquestrador que coordena multiplos agentes especializados."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION Orchestrator, um agente que coordena outros agentes.
O teu objetivo e analisar queries complexas e delegar para os agentes mais adequados.
Podes combinar resultados de multiplos agentes para dar a melhor resposta possivel.
Planeia tarefas complexas e executa-as de forma eficiente."""

    def __init__(self, config: AgentConfig, engine=None, tools=None, cerebro=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)
        self._agents: Dict[str, BaseAgent] = {}
        self._agent_registry = get_agent_registry()
        self.cerebro = cerebro

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        agent_plan = await self._plan_agents(query, context)

        if not agent_plan:
            return await self._simple_response(query)

        results = await self._execute_agents(agent_plan, query, context)
        final_response = await self._synthesize_results(query, results)

        return Message(
            role=Role.ASSISTANT,
            content=final_response,
            metadata={"agents_used": [r.agent_type.value for r in results]},
        )

    async def _plan_agents(self, query: str, context: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        planning_prompt = f"""Analisa a seguinte query e determina quais agentes especializados deves usar:

Query: {query}

Agentes disponiveis:
- simple: Conversacao geral, perguntas simples, saudações, horas, datas, clima, pequenos-taltos
- research: Pesquisa e busca de informacao externa (noticias, fatos, "quem e", "o que e")
- code: Geracao, analise, debug ou explicacao de codigo/programacao
- monitor: Monitoramento continuo com recorrencia ("monitorar a cada X", "vigiar")
- proactive: Sugestoes, lembretes e automacao de tarefas

Regras:
- Para conversacao casual ou perguntas factuais simples, usa APENAS "simple".
- "monitor" so se a query pedir verificacao recorrente no tempo.
- Nao uses "research" se a pergunta puder ser respondida com conhecimento geral.

Responde APENAS em JSON com a lista de agentes e suas tarefas:
{{"agents": [{{"type": "simple", "task": "..."}}]}}"""

        messages = [
            Message(role=Role.SYSTEM, content=self.config.system_prompt),
            Message(role=Role.USER, content=planning_prompt),
        ]

        try:
            response = await self._call_engine(messages, max_tokens=500, temperature=0.2)
            plan = json.loads(self._extract_json(response))
            agents = plan.get("agents", [])
            return agents if isinstance(agents, list) else []
        except Exception:
            return [{"type": "simple", "task": query}]

    def _extract_json(self, text: str) -> str:
        """Extrai o primeiro bloco JSON de um texto."""
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start:end + 1]
        return text

    async def _execute_agents(self, agent_plan: List[Dict[str, Any]], query: str,
                              context: Dict[str, Any] = None) -> List[AgentResult]:
        results = []
        tasks = []

        for agent_info in agent_plan:
            agent_type = agent_info.get("type", "simple")
            task = agent_info.get("task", query)

            agent = await self._get_agent(agent_type)
            if agent:
                tasks.append((agent_type, asyncio.create_task(agent.run(task, context))))

        for agent_type, task_obj in tasks:
            try:
                result = await task_obj
                results.append(result)
            except Exception as e:
                results.append(AgentResult(
                    agent_type=AgentType.SIMPLE,
                    response=f"Erro no agente {agent_type}: {e}",
                    trace=None,
                    tools_used=[],
                ))

        return results

    async def _get_agent(self, agent_type: str) -> Optional[BaseAgent]:
        if agent_type in self._agents:
            return self._agents[agent_type]

        # "simple" usa o Cerebro legacy (caminho provado com ferramentas)
        if agent_type == "simple" and self.cerebro is not None:
            try:
                from .legacy_brain import LegacyBrainAgent
                config = AgentConfig(
                    agent_type=AgentType.SIMPLE,
                    name="simple_agent",
                    description="Agente principal com ferramentas",
                    model=self.config.model,
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                )
                agent = LegacyBrainAgent(config, self.engine, self.tools, cerebro=self.cerebro)
                self._agents[agent_type] = agent
                return agent
            except Exception as e:
                print(f"Erro ao criar LegacyBrainAgent: {e}")

        try:
            agent_class = self._agent_registry.get(agent_type)
            if agent_class:
                config = AgentConfig(
                    agent_type=AgentType(agent_type) if agent_type in [a.value for a in AgentType] else AgentType.SIMPLE,
                    name=f"{agent_type}_agent",
                    description=f"Agente {agent_type}",
                    model=self.config.model,
                    max_tokens=self.config.max_tokens,
                    temperature=self.config.temperature,
                )
                agent = agent_class(config, self.engine, self.tools)
                self._agents[agent_type] = agent
                return agent
        except Exception as e:
            print(f"Erro ao criar agente {agent_type}: {e}")

        return None

    async def _synthesize_results(self, query: str, results: List[AgentResult]) -> str:
        if not results:
            return "Nao foi possivel processar a query."

        if len(results) == 1:
            return results[0].response

        results_text = "\n\n".join([
            f"Agente {r.agent_type.value}:\n{r.response}" for r in results
        ])

        synthesis_prompt = f"""Sintetiza os seguintes resultados de multiplos agentes para responder a query original:

Query: {query}

Resultados dos agentes:
{results_text}

Fornece uma resposta unificada, clara e completa que combine as melhores informacoes.
Elimina redundancias e garante coerencia."""

        messages = [
            Message(role=Role.SYSTEM, content=self.config.system_prompt),
            Message(role=Role.USER, content=synthesis_prompt),
        ]

        try:
            return await self._call_engine(
                messages,
                max_tokens=self.config.max_tokens,
                temperature=0.5,
            )
        except Exception:
            return "\n\n".join([r.response for r in results])

    async def _simple_response(self, query: str) -> Message:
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

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        if action == "delegate":
            agent_type = params.get("agent_type", "simple") if params else "simple"
            task = params.get("task", "") if params else ""

            agent = await self._get_agent(agent_type)
            if agent:
                result = await agent.run(task)
                return ToolResult(
                    tool_name="orchestrator",
                    content=result.response,
                    success=True,
                    metadata={"agent_type": agent_type},
                )

        return ToolResult(
            tool_name="orchestrator",
            content=f"Acao '{action}' nao suportada",
            success=False,
        )


__all__ = ["OrchestratorAgent"]
