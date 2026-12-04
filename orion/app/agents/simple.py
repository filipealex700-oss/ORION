"""Agente simples para conversacao geral."""
from __future__ import annotations

from typing import Any, Dict

from ..core.types import AgentConfig, Message, Role
from .base import BaseAgent


class SimpleAgent(BaseAgent):
    """Agente simples para conversacao geral sem ferramentas."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION, um assistente pessoal inteligente e prestavel.
Responde de forma natural, calorosa e util em portugues.
Sê detalhado mas direto ao ponto, usa exemplos quando ajudarem.
Se nao souberes algo, diz honestamente que nao sabes."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        messages = []

        if self.config.system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self.config.system_prompt))

        messages.extend(self.conversation.window(10))

        if not messages or messages[-1].content != query:
            messages.append(Message(role=Role.USER, content=query))

        response = await self._call_engine(
            messages,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        )

        return Message(role=Role.ASSISTANT, content=response)

    async def act(self, action: str, params: Dict[str, Any] = None):
        from ..core.types import ToolResult
        return ToolResult(
            tool_name="simple",
            content="Agente simples nao suporta acoes",
            success=False,
        )


__all__ = ["SimpleAgent"]
