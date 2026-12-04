"""Sistema de eventos do ORION."""
from __future__ import annotations

import asyncio
import logging
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


class EventType(str, Enum):
    """Tipos de eventos do sistema."""
    SYSTEM_START = "system.start"
    SYSTEM_STOP = "system.stop"
    SYSTEM_ERROR = "system.error"
    AGENT_START = "agent.start"
    AGENT_STOP = "agent.stop"
    AGENT_THINK = "agent.think"
    AGENT_ACT = "agent.act"
    AGENT_RESPOND = "agent.respond"
    MEMORY_STORE = "memory.store"
    MEMORY_RETRIEVE = "memory.retrieve"
    TOOL_CALL = "tool.call"
    TOOL_RESULT = "tool.result"
    VOICE_INPUT = "voice.input"
    VOICE_OUTPUT = "voice.output"
    TELEMETRY_RECORD = "telemetry.record"
    LEARNING_UPDATE = "learning.update"
    LEARNING_CYCLE = "learning.cycle"
    SECURITY_ALERT = "security.alert"


@dataclass(slots=True)
class Event:
    """Evento do sistema."""
    type: EventType
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=lambda: __import__('time').time())
    source: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "source": self.source
        }


class EventBus:
    """Barramento de eventos."""
    
    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = defaultdict(list)
        self._async_subscribers: Dict[EventType, List[Callable]] = defaultdict(list)
        self._lock = threading.Lock()
        self._event_history: List[Event] = []
        self._max_history = 1000
        self._running = False
    
    def subscribe(self, event_type: EventType, callback: Callable) -> None:
        with self._lock:
            if asyncio.iscoroutinefunction(callback):
                self._async_subscribers[event_type].append(callback)
            else:
                self._subscribers[event_type].append(callback)
    
    def unsubscribe(self, event_type: EventType, callback: Callable) -> None:
        with self._lock:
            if callback in self._subscribers.get(event_type, []):
                self._subscribers[event_type].remove(callback)
            if callback in self._async_subscribers.get(event_type, []):
                self._async_subscribers[event_type].remove(callback)
    
    def publish(self, event_type: EventType, data: Dict[str, Any] = None, source: str = "") -> None:
        event = Event(type=event_type, data=data or {}, source=source)
        
        with self._lock:
            self._event_history.append(event)
            if len(self._event_history) > self._max_history:
                self._event_history = self._event_history[-self._max_history:]
        
        for callback in self._subscribers.get(event_type, []):
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Erro no callback sincrono: {e}")
    
    def get_history(self, event_type: Optional[EventType] = None, limit: int = 100) -> List[Event]:
        with self._lock:
            if event_type:
                events = [e for e in self._event_history if e.type == event_type]
            else:
                events = self._event_history.copy()
            return events[-limit:]
    
    def clear_history(self) -> None:
        with self._lock:
            self._event_history.clear()
    
    def start(self) -> None:
        self._running = True
        self.publish(EventType.SYSTEM_START, {"message": "EventBus iniciado"}, source="eventbus")
    
    def stop(self) -> None:
        self._running = False
        self.publish(EventType.SYSTEM_STOP, {"message": "EventBus parado"}, source="eventbus")
    
    @property
    def is_running(self) -> bool:
        return self._running


_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus


def publish_event(event_type: EventType, data: Dict[str, Any] = None, source: str = "") -> None:
    get_event_bus().publish(event_type, data, source)


def subscribe_event(event_type: EventType, callback: Callable) -> None:
    get_event_bus().subscribe(event_type, callback)


__all__ = [
    "Event",
    "EventBus",
    "EventType",
    "get_event_bus",
    "publish_event",
    "subscribe_event",
]
