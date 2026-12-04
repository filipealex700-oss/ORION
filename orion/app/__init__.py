"""ORION Core - Framework profissional de IA local.

Arquitetura profissional de agentes, tools e memoria,
adaptada para o ORION: assistente pessoal local para
Windows, com foco em portugues, voz e auto-aprendizagem.
"""

__version__ = "2.0.0"
__author__ = "AXIOM GUARD"

from .core import (
    AgentConfig,
    AgentResult,
    AgentType,
    AgentRegistry,
    ConfigurationError,
    Conversation,
    EngineConfig,
    EngineRegistry,
    Event,
    EventBus,
    EventType,
    GpuInfo,
    HardwareInfo,
    OrionConfig,
    LearningConfig,
    MemoryConfig,
    MemoryRegistry,
    Message,
    ModelSpec,
    OrchestratorConfig,
    Quantization,
    Registry,
    Role,
    RoutingContext,
    SecurityConfig,
    SkillRegistry,
    StepType,
    TelemetryConfig,
    TelemetryRecord,
    ToolCall,
    ToolRegistry,
    ToolResult,
    Trace,
    TraceStep,
    VoiceConfig,
    detect_hardware,
    ensure_dirs,
    get_agent_registry,
    get_cache_dir,
    get_config_dir,
    get_config_path,
    get_data_dir,
    get_engine_registry,
    get_event_bus,
    get_legacy_config_path,
    get_log_dir,
    get_memory_registry,
    get_project_root,
    get_skill_registry,
    get_tool_registry,
    load_config,
    publish_event,
    save_config,
    subscribe_event,
)

from .agents import (
    BaseAgent,
    SimpleAgent,
    ResearchAgent,
    CodeAgent,
    MonitorAgent,
    OrchestratorAgent,
    ProactiveAgent,
)

from .engine import (
    BaseEngine,
    LlamaCppEngine,
    OllamaEngine,
    OpenAIEngine,
)

from .memory import (
    BaseMemory,
    SQLiteMemory,
)

from .legacy import LegacyContext, make_tool_wrappers

from .telemetry.store import TelemetryStore

from .system import OrionSystem, get_orion_system, main

__all__ = [
    "__version__",
    "__author__",
    # Types
    "AgentConfig", "AgentResult", "AgentType", "Conversation", "Message",
    "ModelSpec", "Quantization", "Role", "RoutingContext", "StepType",
    "TelemetryRecord", "ToolCall", "ToolResult", "Trace", "TraceStep",
    # Config
    "EngineConfig", "GpuInfo", "HardwareInfo", "OrionConfig",
    "LearningConfig", "MemoryConfig", "OrchestratorConfig",
    "SecurityConfig", "TelemetryConfig", "VoiceConfig",
    "detect_hardware", "load_config", "save_config",
    # Events
    "Event", "EventBus", "EventType", "get_event_bus",
    "publish_event", "subscribe_event",
    # Paths
    "ConfigurationError", "ensure_dirs", "get_cache_dir", "get_config_dir",
    "get_config_path", "get_data_dir", "get_legacy_config_path",
    "get_log_dir", "get_project_root",
    # Registry
    "AgentRegistry", "EngineRegistry", "MemoryRegistry", "Registry",
    "SkillRegistry", "ToolRegistry",
    "get_agent_registry", "get_engine_registry", "get_memory_registry",
    "get_skill_registry", "get_tool_registry",
    # Agents
    "BaseAgent", "SimpleAgent", "ResearchAgent", "CodeAgent",
    "MonitorAgent", "OrchestratorAgent", "ProactiveAgent",
    # Engines
    "BaseEngine", "LlamaCppEngine", "OllamaEngine", "OpenAIEngine",
    # Memory
    "BaseMemory", "SQLiteMemory",
    # Legacy bridge
    "LegacyContext", "make_tool_wrappers",
    # Telemetry
    "TelemetryStore",
    # System
    "OrionSystem", "get_orion_system", "main",
]
