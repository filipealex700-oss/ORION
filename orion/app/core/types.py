"""Tipos canonicos partilhados por todos os modulos do ORION."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence


class Role(str, Enum):
    """Papeis de mensagem de chat."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Quantization(str, Enum):
    """Formatos de quantizacao de modelos."""
    NONE = "none"
    FP8 = "fp8"
    FP4 = "fp4"
    INT8 = "int8"
    INT4 = "int4"
    GGUF = "gguf"
    GGUF_Q4 = "gguf_q4"
    GGUF_Q8 = "gguf_q8"


class StepType(str, Enum):
    """Tipos de passos dentro de um trace de agente."""
    ROUTE = "route"
    RETRIEVE = "retrieve"
    GENERATE = "generate"
    TOOL_CALL = "tool_call"
    RESPOND = "respond"


class AgentType(str, Enum):
    """Tipos de agentes disponiveis."""
    SIMPLE = "simple"
    RESEARCH = "research"
    CODE = "code"
    MONITOR = "monitor"
    ORCHESTRATOR = "orchestrator"
    PROACTIVE = "proactive"


@dataclass(slots=True)
class ToolCall:
    """Uma unica invocacao de ferramenta."""
    id: str
    name: str
    arguments: str


@dataclass(slots=True)
class Message:
    """Uma unica mensagem de chat."""
    role: Role
    content: str | None = ""
    name: Optional[str] = None
    tool_calls: Optional[List[ToolCall]] = None
    tool_call_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    images: Optional[List[str]] = None

    @property
    def text(self) -> str:
        return self.content or ""


@dataclass(slots=True)
class Conversation:
    """Lista ordenada de mensagens."""
    messages: List[Message] = field(default_factory=list)
    max_messages: Optional[int] = None

    def add(self, message: Message) -> None:
        self.messages.append(message)
        if self.max_messages is not None and len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages:]

    def window(self, n: int) -> List[Message]:
        if n <= 0:
            return []
        return self.messages[-n:]


@dataclass(slots=True)
class ModelSpec:
    """Metadados de um modelo de linguagem."""
    model_id: str
    name: str
    parameter_count_b: float
    context_length: int
    active_parameter_count_b: Optional[float] = None
    quantization: Quantization = Quantization.NONE
    min_vram_gb: float = 0.0
    supported_engines: Sequence[str] = ()
    provider: str = ""
    requires_api_key: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ToolResult:
    """Resultado de uma invocacao de ferramenta."""
    tool_name: str
    content: str
    success: bool = True
    usage: Dict[str, Any] = field(default_factory=dict)
    cost_usd: float = 0.0
    latency_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TelemetryRecord:
    """Observacao de telemetria."""
    timestamp: float
    model_id: str
    prompt_tokens: int = 0
    prompt_tokens_evaluated: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_seconds: float = 0.0
    ttft: float = 0.0
    cost_usd: float = 0.0
    energy_joules: float = 0.0
    power_watts: float = 0.0
    gpu_utilization_pct: float = 0.0
    gpu_memory_used_gb: float = 0.0
    gpu_temperature_c: float = 0.0
    throughput_tok_per_sec: float = 0.0
    energy_per_output_token_joules: float = 0.0
    throughput_per_watt: float = 0.0
    is_streaming: bool = False
    engine: str = ""
    agent: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


def _trace_id() -> str:
    return uuid.uuid4().hex[:16]


@dataclass(slots=True)
class TraceStep:
    """Um passo dentro de um trace."""
    step_type: StepType
    timestamp: float
    duration_seconds: float = 0.0
    input: Dict[str, Any] = field(default_factory=dict)
    output: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Trace:
    """Trace completo de um agente."""
    trace_id: str = field(default_factory=_trace_id)
    query: str = ""
    agent: str = ""
    model: str = ""
    engine: str = ""
    steps: List[TraceStep] = field(default_factory=list)
    result: str = ""
    outcome: Optional[str] = None
    feedback: Optional[float] = None
    started_at: float = 0.0
    ended_at: float = 0.0
    total_tokens: int = 0
    total_latency_seconds: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_step(self, step: TraceStep) -> None:
        self.steps.append(step)
        self.total_latency_seconds += step.duration_seconds
        self.total_tokens += step.output.get("tokens", 0)


@dataclass(slots=True)
class RoutingContext:
    """Contexto para roteamento de modelo."""
    query: str = ""
    query_length: int = 0
    has_code: bool = False
    has_math: bool = False
    has_reasoning: bool = False
    language: str = "pt"
    urgency: float = 0.5
    complexity_score: float = 0.0
    suggested_max_tokens: int = 1024
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentConfig:
    """Configuracao de um agente."""
    agent_type: AgentType
    name: str
    description: str
    model: str = ""
    max_tokens: int = 2048
    temperature: float = 0.7
    tools: List[str] = field(default_factory=list)
    system_prompt: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentResult:
    """Resultado de um agente."""
    agent_type: AgentType
    response: str
    trace: Optional[Trace] = None
    tools_used: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


__all__ = [
    "AgentConfig",
    "AgentResult",
    "AgentType",
    "Conversation",
    "Message",
    "ModelSpec",
    "Quantization",
    "Role",
    "RoutingContext",
    "StepType",
    "TelemetryRecord",
    "ToolCall",
    "ToolResult",
    "Trace",
    "TraceStep",
]
