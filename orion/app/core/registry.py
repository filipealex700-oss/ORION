"""Registry para gerenciar componentes do ORION."""
from __future__ import annotations

import importlib
from typing import Any, Dict, List, Optional


class Registry:
    """Registry generico para componentes."""

    def __init__(self, name: str):
        self.name = name
        self._items: Dict[str, Any] = {}
        self._factories: Dict[str, Any] = {}

    def register(self, key: str, item: Any = None):
        if item is None:
            def decorator(func):
                self._items[key] = func
                return func
            return decorator
        self._items[key] = item
        return item

    def register_factory(self, key: str, factory):
        self._factories[key] = factory

    def get(self, key: str, default: Any = None) -> Any:
        return self._items.get(key, default)

    def create(self, key: str, **kwargs) -> Any:
        if key not in self._factories:
            raise KeyError(f"Factory '{key}' nao encontrada no registry '{self.name}'")
        return self._factories[key](**kwargs)

    def contains(self, key: str) -> bool:
        return key in self._items or key in self._factories

    def keys(self) -> List[str]:
        return list(set(list(self._items.keys()) + list(self._factories.keys())))

    def items(self):
        return self._items.items()

    def clear(self) -> None:
        self._items.clear()
        self._factories.clear()


class EngineRegistry(Registry):
    """Registry para engines de inferencia."""

    def __init__(self):
        super().__init__("engines")
        self._register_builtin_engines()

    def _register_builtin_engines(self):
        try:
            from orion.app.engine.llama_cpp import LlamaCppEngine
            self.register("llama_cpp", LlamaCppEngine)
        except ImportError:
            pass
        try:
            from orion.app.engine.ollama import OllamaEngine
            self.register("ollama", OllamaEngine)
        except ImportError:
            pass
        try:
            from orion.app.engine.openai import OpenAIEngine
            self.register("openai", OpenAIEngine)
        except ImportError:
            pass


class AgentRegistry(Registry):
    """Registry para agentes."""

    def __init__(self):
        super().__init__("agents")
        self._register_builtin_agents()

    def _register_builtin_agents(self):
        try:
            from orion.app.agents.simple import SimpleAgent
            self.register("simple", SimpleAgent)
        except ImportError:
            pass
        try:
            from orion.app.agents.research import ResearchAgent
            self.register("research", ResearchAgent)
        except ImportError:
            pass
        try:
            from orion.app.agents.code import CodeAgent
            self.register("code", CodeAgent)
        except ImportError:
            pass
        try:
            from orion.app.agents.monitor import MonitorAgent
            self.register("monitor", MonitorAgent)
        except ImportError:
            pass
        try:
            from orion.app.agents.orchestrator import OrchestratorAgent
            self.register("orchestrator", OrchestratorAgent)
        except ImportError:
            pass
        try:
            from orion.app.agents.proactive import ProactiveAgent
            self.register("proactive", ProactiveAgent)
        except ImportError:
            pass


class MemoryRegistry(Registry):
    """Registry para backends de memoria."""

    def __init__(self):
        super().__init__("memory")
        self._register_builtin_backends()

    def _register_builtin_backends(self):
        try:
            from orion.app.memory.sqlite import SQLiteMemory
            self.register("sqlite", SQLiteMemory)
        except ImportError:
            pass


class ToolRegistry(Registry):
    """Registry para ferramentas."""

    def __init__(self):
        super().__init__("tools")


class SkillRegistry(Registry):
    """Registry para skills."""

    def __init__(self):
        super().__init__("skills")


_engine_registry: Optional[EngineRegistry] = None
_agent_registry: Optional[AgentRegistry] = None
_memory_registry: Optional[MemoryRegistry] = None
_tool_registry: Optional[ToolRegistry] = None
_skill_registry: Optional[SkillRegistry] = None


def get_engine_registry() -> EngineRegistry:
    global _engine_registry
    if _engine_registry is None:
        _engine_registry = EngineRegistry()
    return _engine_registry


def get_agent_registry() -> AgentRegistry:
    global _agent_registry
    if _agent_registry is None:
        _agent_registry = AgentRegistry()
    return _agent_registry


def get_memory_registry() -> MemoryRegistry:
    global _memory_registry
    if _memory_registry is None:
        _memory_registry = MemoryRegistry()
    return _memory_registry


def get_tool_registry() -> ToolRegistry:
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = ToolRegistry()
    return _tool_registry


def get_skill_registry() -> SkillRegistry:
    global _skill_registry
    if _skill_registry is None:
        _skill_registry = SkillRegistry()
    return _skill_registry


__all__ = [
    "AgentRegistry",
    "EngineRegistry",
    "MemoryRegistry",
    "Registry",
    "SkillRegistry",
    "ToolRegistry",
    "get_agent_registry",
    "get_engine_registry",
    "get_memory_registry",
    "get_skill_registry",
    "get_tool_registry",
]
