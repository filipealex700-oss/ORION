"""Classe base para todos os agentes do ORION."""
from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..core.types import (
    AgentConfig,
    AgentResult,
    AgentType,
    Conversation,
    Message,
    Role,
    StepType,
    ToolCall,
    ToolResult,
    Trace,
    TraceStep,
)
from ..core.events import EventType, publish_event


class BaseAgent(ABC):
    """Classe base abstrata para todos os agentes."""

    def __init__(self, config: AgentConfig, engine=None, tools=None):
        self.config = config
        self.engine = engine
        self.tools = tools or {}
        self.conversation = Conversation(max_messages=20)
        self._running = False
        self._current_trace: Optional[Trace] = None

    @property
    def agent_type(self) -> AgentType:
        return self.config.agent_type

    @property
    def name(self) -> str:
        return self.config.name

    @abstractmethod
    async def think(self, query: str, context: Dict[str, Any] = None) -> Message:
        """Processa uma query e retorna uma mensagem."""
        pass

    @abstractmethod
    async def act(self, action: str, params: Dict[str, Any] = None) -> ToolResult:
        """Executa uma acao."""
        pass

    async def respond(self, response: str, metadata: Dict[str, Any] = None) -> AgentResult:
        """Gera uma resposta final."""
        if self._current_trace:
            self._current_trace.result = response
            self._current_trace.ended_at = time.time()
            self._current_trace.outcome = "success"

        return AgentResult(
            agent_type=self.agent_type,
            response=response,
            trace=self._current_trace,
            tools_used=[],
            metadata=metadata or {},
        )

    def start_trace(self, query: str) -> Trace:
        self._current_trace = Trace(
            query=query,
            agent=self.name,
            model=self.config.model,
            engine=self.engine.__class__.__name__ if self.engine else "",
            started_at=time.time(),
        )
        return self._current_trace

    def add_step(self, step_type: StepType, input_data: Dict[str, Any] = None,
                 output_data: Dict[str, Any] = None, duration: float = 0.0) -> None:
        if self._current_trace:
            step = TraceStep(
                step_type=step_type,
                timestamp=time.time(),
                duration_seconds=duration,
                input=input_data or {},
                output=output_data or {},
            )
            self._current_trace.add_step(step)

    def _create_message(self, role: Role, content: str, **kwargs) -> Message:
        return Message(role=role, content=content, **kwargs)

    def _add_to_conversation(self, message: Message) -> None:
        self.conversation.add(message)

    async def _call_engine(self, messages: List[Message], **kwargs) -> str:
        if not self.engine:
            raise RuntimeError("Engine nao configurado")

        start_time = time.time()
        try:
            response = await self.engine.generate(messages, **kwargs)
            duration = time.time() - start_time

            self.add_step(
                StepType.GENERATE,
                input_data={"messages": [m.text for m in messages]},
                output_data={"response": response[:500], "tokens": len(response.split())},
                duration=duration,
            )

            return response
        except Exception as e:
            self.add_step(
                StepType.GENERATE,
                input_data={"messages": [m.text for m in messages]},
                output_data={"error": str(e)},
                duration=time.time() - start_time,
            )
            raise

    async def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> ToolResult:
        if tool_name not in self.tools:
            return ToolResult(
                tool_name=tool_name,
                content=f"Ferramenta '{tool_name}' nao encontrada",
                success=False,
            )

        start_time = time.time()
        try:
            tool = self.tools[tool_name]
            if asyncio.iscoroutinefunction(tool):
                result = await tool(**arguments)
            elif hasattr(tool, "execute") and asyncio.iscoroutinefunction(tool.execute):
                result = await tool.execute(**arguments)
            else:
                result = tool(**arguments) if callable(tool) else tool

            duration = time.time() - start_time

            content = result.content if hasattr(result, "content") else str(result)
            self.add_step(
                StepType.TOOL_CALL,
                input_data={"tool": tool_name, "arguments": arguments},
                output_data={"result": content[:500]},
                duration=duration,
            )

            if isinstance(result, ToolResult):
                return result
            return ToolResult(tool_name=tool_name, content=content, success=True)
        except Exception as e:
            return ToolResult(
                tool_name=tool_name,
                content=f"Erro ao executar ferramenta: {e}",
                success=False,
                latency_seconds=time.time() - start_time,
            )

    def _parse_tool_calls(self, response: str) -> List[ToolCall]:
        """Parse tool calls de uma resposta no formato [TOOL: name(args)]."""
        tool_calls = []
        pattern = r'\[TOOL:\s*(\w+)\(([^)]*)\)\]'
        matches = re.findall(pattern, response)
        for i, (name, args) in enumerate(matches):
            tool_calls.append(ToolCall(id=f"call_{i}", name=name, arguments=args.strip()))
        return tool_calls

    async def run(self, query: str, context: Dict[str, Any] = None) -> AgentResult:
        """Executa o agente com uma query."""
        self._running = True
        publish_event(EventType.AGENT_START, {
            "agent": self.name,
            "agent_type": self.agent_type.value,
            "query": query,
        }, source=self.name)

        tools_used = []
        try:
            self.start_trace(query)

            user_msg = self._create_message(Role.USER, query)
            self._add_to_conversation(user_msg)

            response_msg = await self.think(query, context)
            self._add_to_conversation(response_msg)

            tool_calls = self._parse_tool_calls(response_msg.content or "")

            for tool_call in tool_calls:
                try:
                    args = json.loads(tool_call.arguments) if tool_call.arguments else {}
                    if not isinstance(args, dict):
                        args = {}
                except Exception:
                    args = {}

                result = await self._call_tool(tool_call.name, args)
                tools_used.append(tool_call.name)

                tool_msg = self._create_message(
                    Role.TOOL,
                    result.content,
                    tool_call_id=tool_call.id,
                )
                self._add_to_conversation(tool_msg)

            if tools_used:
                final_response = await self._call_engine(
                    self.conversation.window(10),
                    max_tokens=self.config.max_tokens,
                )
                response_msg = self._create_message(Role.ASSISTANT, final_response)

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

    def stop(self) -> None:
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running


__all__ = ["BaseAgent"]
