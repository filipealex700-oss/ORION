"""Agente de pesquisa para buscas e analise de informacao."""
from __future__ import annotations

import re
from typing import Any, Dict, List

from ..core.types import AgentConfig, Message, Role, ToolResult
from .base import BaseAgent


class ResearchAgent(BaseAgent):
    """Agente especializado em pesquisa e analise de informacao."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION Research, um agente especializado em pesquisa.
O teu objetivo e encontrar, analisar e sintetizar informacao de forma rigorosa.
Usa ferramentas de pesquisa quando necessario.
Apresenta os resultados de forma estruturada e cita as fontes quando possivel."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        needs_research = self._needs_research(query)

        if needs_research and "web_search" in self.tools:
            search_result = await self._call_tool("web_search", {"query": query})
            if search_result.success:
                analysis = await self._analyze_results(query, search_result.content)
                return Message(
                    role=Role.ASSISTANT,
                    content=analysis,
                    metadata={
                        "research_performed": True,
                        "sources": self._extract_sources(search_result.content),
                    },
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

    def _needs_research(self, query: str) -> bool:
        keywords = [
            "pesquisar", "buscar", "encontrar", "informacao", "dados",
            "noticias", "atual", "recente", "hoje", "agora",
            "quem e", "o que e", "como funciona", "por que",
            "latest", "current", "news", "research", "find",
        ]
        query_lower = query.lower()
        return any(k in query_lower for k in keywords)

    async def _analyze_results(self, query: str, search_content: str) -> str:
        prompt = f"""Analisa os seguintes resultados de pesquisa para a query: "{query}"

Resultados:
{search_content}

Fornece uma analise estruturada com:
1. Resumo executivo
2. Pontos principais
3. Conclusoes
4. Fontes (se disponiveis)

Seja objetivo e cite as fontes quando possivel."""

        messages = [
            Message(role=Role.SYSTEM, content=self.config.system_prompt),
            Message(role=Role.USER, content=prompt),
        ]

        return await self._call_engine(
            messages,
            max_tokens=self.config.max_tokens,
            temperature=0.3,
        )

    def _extract_sources(self, content: str) -> List[str]:
        urls = re.findall(r'https?://[^\s]+', content)
        return urls[:5]

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        if action == "search":
            query = params.get("query", "") if params else ""
            if "web_search" in self.tools:
                return await self._call_tool("web_search", {"query": query})

        return ToolResult(
            tool_name="research",
            content=f"Acao '{action}' nao suportada",
            success=False,
        )


__all__ = ["ResearchAgent"]
