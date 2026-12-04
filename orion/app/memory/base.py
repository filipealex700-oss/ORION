"""Classe base para sistemas de memoria."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..core.types import Message
from ..core.events import EventType, publish_event


class BaseMemory(ABC):
    """Classe base abstrata para sistemas de memoria."""

    def __init__(self, config=None, db_path: str = None):
        self.config = config
        self.db_path = db_path or ""
        self._initialized = False

    @property
    def name(self) -> str:
        return self.__class__.__name__

    @abstractmethod
    async def initialize(self) -> None:
        pass

    @abstractmethod
    async def store(self, content: str, metadata: Dict[str, Any] = None) -> str:
        pass

    @abstractmethod
    async def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def delete(self, doc_id: str) -> bool:
        pass

    @abstractmethod
    async def clear(self) -> bool:
        pass

    async def store_message(self, message: Message, session_id: str = "") -> str:
        content = f"{message.role.value}: {message.content}"
        metadata = {
            "role": message.role.value,
            "timestamp": time.time(),
            "session_id": session_id,
            "message_metadata": message.metadata,
        }
        doc_id = await self.store(content, metadata)
        try:
            publish_event(EventType.MEMORY_STORE, {
                "doc_id": doc_id,
                "content_preview": content[:100],
            }, source=self.name)
        except Exception:
            pass
        return doc_id

    async def retrieve_context(self, query: str, top_k: int = 5,
                               session_id: str = "") -> List[Dict[str, Any]]:
        results = await self.retrieve(query, top_k=top_k)
        if session_id:
            results = [
                r for r in results
                if r.get("metadata", {}).get("session_id") == session_id
            ]
        return results

    async def get_stats(self) -> Dict[str, Any]:
        return {"backend": self.name, "initialized": self._initialized}

    @property
    def is_initialized(self) -> bool:
        return self._initialized


__all__ = ["BaseMemory"]
