"""Agente de codigo para geracao e analise de codigo."""
from __future__ import annotations

from typing import Any, Dict

from ..core.types import AgentConfig, Message, Role, ToolResult
from .base import BaseAgent


class CodeAgent(BaseAgent):
    """Agente especializado em codigo e programacao."""

    DEFAULT_SYSTEM_PROMPT = """Es o ORION Code, um agente especializado em programacao.
O teu objetivo e ajudar com codigo de forma precisa e eficiente.
Podes gerar codigo, analisar codigo existente, debugar e otimizar.
Usa boas praticas de programacao e explica o codigo quando necessario.
Responde sempre em portugues, com codigo em blocos markdown."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        if not config.system_prompt:
            config.system_prompt = self.DEFAULT_SYSTEM_PROMPT
        super().__init__(config, engine, tools)

    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        task_type = self._determine_task_type(query)

        messages = [
            Message(role=Role.SYSTEM, content=self.config.system_prompt),
            *self.conversation.window(10),
        ]

        if task_type == "generate":
            content = self._build_generation_prompt(query)
        elif task_type == "analyze":
            content = self._build_analysis_prompt(query)
        elif task_type == "debug":
            content = self._build_debug_prompt(query)
        else:
            content = query

        messages.append(Message(role=Role.USER, content=content))

        response = await self._call_engine(
            messages,
            max_tokens=self.config.max_tokens,
            temperature=0.2,
            top_p=0.9,
        )

        return Message(
            role=Role.ASSISTANT,
            content=response,
            metadata={"task_type": task_type},
        )

    def _determine_task_type(self, query: str) -> str:
        q = query.lower()
        if any(w in q for w in ["criar", "gerar", "escrever", "fazer", "implementar", "código", "codigo"]):
            return "generate"
        if any(w in q for w in ["analisar", "explicar", "revisar", "otimizar"]):
            return "analyze"
        if any(w in q for w in ["debug", "erro", "bug", "corrigir", "problema"]):
            return "debug"
        if any(w in q for w in ["refatorar", "melhorar", "limpar"]):
            return "refactor"
        return "general"

    def _build_generation_prompt(self, query: str) -> str:
        return f"""Gera codigo para a seguinte tarefa:

{query}

Fornece:
1. Codigo completo e funcional em blocos markdown
2. Explicacao breve do que faz
3. Exemplo de uso (se aplicavel)
4. Dependencias necessarias

Usa boas praticas e inclui comentarios quando apropriado."""

    def _build_analysis_prompt(self, query: str) -> str:
        return f"""Analisa o seguinte codigo:

{query}

Fornece:
1. Explicacao do que o codigo faz
2. Identificacao de problemas potenciais
3. Sugestoes de melhoria
4. Boas praticas aplicaveis
5. Complexidade (tempo/espaco) se relevante"""

    def _build_debug_prompt(self, query: str) -> str:
        return f"""Debug o seguinte codigo ou problema:

{query}

Identifica:
1. A causa provavel do problema
2. Solucao passo a passo
3. Codigo corrigido
4. Como evitar problemas semelhantes"""

    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        if action == "execute":
            code = params.get("code", "") if params else ""
            if "code_interpreter" in self.tools:
                return await self._call_tool("code_interpreter", {"code": code})

        return ToolResult(
            tool_name="code",
            content=f"Acao '{action}' nao suportada",
            success=False,
        )


__all__ = ["CodeAgent"]
