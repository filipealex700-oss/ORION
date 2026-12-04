"""Classe base para engines de inferencia."""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..core.types import Message, TelemetryRecord
from ..core.events import EventType, publish_event


class BaseEngine(ABC):
    """Classe base abstrata para engines de inferencia."""

    def __init__(self, config=None):
        self.config = config
        self._initialized = False
        self._last_telemetry: Optional[TelemetryRecord] = None

    @property
    def name(self) -> str:
        return self.__class__.__name__

    @abstractmethod
    async def initialize(self) -> None:
        pass

    @abstractmethod
    async def generate(self, messages: List[Message], **kwargs) -> str:
        pass

    @abstractmethod
    async def generate_stream(self, messages: List[Message], **kwargs):
        pass

    async def embed(self, text: str) -> List[float]:
        raise NotImplementedError("Embedding nao suportado por este engine")

    async def count_tokens(self, text: str) -> int:
        return max(1, len(text) // 4)

    def _record_telemetry(self, prompt_tokens: int, completion_tokens: int,
                          latency: float, ttft: float = 0.0, **kwargs) -> TelemetryRecord:
        record = TelemetryRecord(
            timestamp=time.time(),
            model_id=getattr(self.config, "model", "") if self.config else "",
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_seconds=latency,
            ttft=ttft,
            throughput_tok_per_sec=completion_tokens / latency if latency > 0 else 0,
            engine=self.name,
            **kwargs,
        )
        self._last_telemetry = record
        try:
            publish_event(EventType.TELEMETRY_RECORD, {
                "engine": self.name,
                "latency": latency,
                "tokens": record.total_tokens,
            }, source=self.name)
        except Exception:
            pass
        return record

    @property
    def is_initialized(self) -> bool:
        return self._initialized

    async def health_check(self) -> bool:
        try:
            await self.generate([Message(role="user", content="test")], max_tokens=1)
            return True
        except Exception:
            return False


__all__ = ["BaseEngine"]
