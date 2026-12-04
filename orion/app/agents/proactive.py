"""Agente proativo para sugestoes e automacao."""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from ..core.types import AgentConfig, Message, Role, ToolResult
from .base import BaseAgent


class ProactiveAgent(BaseAgent):
    """Agente proativo que sugere acoes e automatiza tarefas."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION Proactive, um agente que antecipa necessidades.
O teu objetivo e observar padroes de uso e sugerir acoes uteis.
Podes automatizar tarefas repetitivas e lembrar o utilizador de coisas importantes.
Se proativo mas nao invasivo - so sugere quando realmente util."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)
        self._patterns: Dict[str, Any] = {}
        self._suggestions: List[Dict[str, Any]] = []
        self._last_analysis: float = 0

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        should_suggest = self._should_make_suggestion()

        if should_suggest:
            suggestion = await self._generate_suggestion(query, context)
            if suggestion:
                return Message(
                    role=Role.ASSISTANT,
                    content=suggestion,
                    metadata={"proactive": True},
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

    def _should_make_suggestion(self) -> bool:
        current_time = time.time()
        if current_time - self._last_analysis < 300:
            return False
        return len(self._patterns) > 0 or len(self._suggestions) > 0

    async def _generate_suggestion(self, query: str, context: Dict[str, Any] = None) -> Optional[str]:
        await self._analyze_patterns()
        if self._suggestions:
            suggestion = self._suggestions.pop(0)
            return suggestion.get("message", "")
        return None

    async def _analyze_patterns(self) -> None:
        try:
            history = self.conversation.messages[-20:]
            if len(history) < 5:
                return

            history_text = "\n".join([
                f"{m.role.value}: {(m.content or '')[:100]}" for m in history
            ])

            analysis_prompt = f"""Analisa as seguintes mensagens para identificar padroes de uso e oportunidades de ajuda:

{history_text}

Identifica:
1. Tarefas repetitivas que podem ser automatizadas
2. Informacoes que o utilizador pode precisar
3. Oportunidades de melhoria no fluxo de trabalho

Responde APENAS em JSON:
{{"suggestions": [{{"type": "automation|reminder|tip", "message": "...", "priority": "high|medium|low"}}]}}"""

            messages = [
                Message(role=Role.SYSTEM, content=self.config.system_prompt),
                Message(role=Role.USER, content=analysis_prompt),
            ]

            response = await self._call_engine(messages, max_tokens=500, temperature=0.3)

            data = json.loads(self._extract_json(response))
            self._suggestions = data.get("suggestions", [])
            self._last_analysis = time.time()
        except Exception as e:
            print(f"Erro ao analisar padroes: {e}")

    def _extract_json(self, text: str) -> str:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start:end + 1]
        return text

    def add_pattern(self, pattern_type: str, data: Dict[str, Any]) -> None:
        if pattern_type not in self._patterns:
            self._patterns[pattern_type] = []
        self._patterns[pattern_type].append({"timestamp": time.time(), "data": data})
        if len(self._patterns[pattern_type]) > 100:
            self._patterns[pattern_type] = self._patterns[pattern_type][-100:]

    def get_suggestions(self) -> List[Dict[str, Any]]:
        return self._suggestions.copy()

    def clear_suggestions(self) -> None:
        self._suggestions.clear()

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        if action == "analyze":
            await self._analyze_patterns()
            return ToolResult(
                tool_name="proactive",
                content=f"Analise concluida. {len(self._suggestions)} sugestoes geradas.",
                success=True,
            )
        elif action == "suggestions":
            return ToolResult(
                tool_name="proactive",
                content=str(self.get_suggestions()),
                success=True,
            )
        elif action == "clear":
            self.clear_suggestions()
            return ToolResult(
                tool_name="proactive",
                content="Sugestoes limpas",
                success=True,
            )

        return ToolResult(
            tool_name="proactive",
            content=f"Acao '{action}' nao suportada",
            success=False,
        )


__all__ = ["ProactiveAgent"]
