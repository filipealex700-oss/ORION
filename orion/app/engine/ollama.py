"""Engine para Ollama."""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import aiohttp

from ..core.types import Message
from .base import BaseEngine


class OllamaEngine(BaseEngine):
    """Engine para Ollama."""

    def __init__(self, config=None):
        super().__init__(config)
        self._session: Optional[aiohttp.ClientSession] = None

    @property
    def _base_url(self) -> str:
        url = getattr(self.config, "url", None) or "http://localhost:11434"
        return url.rstrip("/")

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._session = aiohttp.ClientSession()
        if not await self._check_server():
            await self._session.close()
            self._session = None
            raise ConnectionError("Ollama nao esta a correr")
        self._initialized = True

    async def _check_server(self) -> bool:
        try:
            async with self._session.get(
                f"{self._base_url}/api/tags",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def generate(self, messages: List[Message], **kwargs) -> str:
        if not self._initialized:
            await self.initialize()

        start_time = time.time()
        prompt = self._convert_messages_to_prompt(messages)

        payload = {
            "model": getattr(self.config, "model", "") or "llama3.2",
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": kwargs.get(
                    "temperature",
                    getattr(self.config, "temperature", 0.7) if self.config else 0.7,
                ),
                "num_predict": kwargs.get(
                    "max_tokens",
                    getattr(self.config, "max_tokens", 2048) if self.config else 2048,
                ),
                "top_p": kwargs.get("top_p", 0.9),
            },
        }

        try:
            async with self._session.post(
                f"{self._base_url}/api/generate",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=180),
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise Exception(f"Erro Ollama: {resp.status} - {error_text}")

                data = await resp.json()
                response = data.get("response", "")

                eval_count = data.get("eval_count", 0)
                prompt_eval_count = data.get("prompt_eval_count", 0)

                latency = time.time() - start_time
                self._record_telemetry(prompt_eval_count, eval_count, latency)

                return response
        except Exception as e:
            latency = time.time() - start_time
            self._record_telemetry(0, 0, latency, error=str(e))
            raise

    async def generate_stream(self, messages: List[Message], **kwargs):
        if not self._initialized:
            await self.initialize()

        prompt = self._convert_messages_to_prompt(messages)

        payload = {
            "model": getattr(self.config, "model", "") or "llama3.2",
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": kwargs.get(
                    "temperature",
                    getattr(self.config, "temperature", 0.7) if self.config else 0.7,
                ),
                "num_predict": kwargs.get(
                    "max_tokens",
                    getattr(self.config, "max_tokens", 2048) if self.config else 2048,
                ),
                "top_p": kwargs.get("top_p", 0.9),
            },
        }

        async with self._session.post(
            f"{self._base_url}/api/generate",
            json=payload,
            timeout=aiohttp.ClientTimeout(total=180),
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"Erro Ollama: {resp.status} - {error_text}")

            async for line in resp.content:
                line = line.decode("utf-8").strip()
                if line:
                    try:
                        data = json.loads(line)
                        content = data.get("response", "")
                        if content:
                            yield content
                        if data.get("done", False):
                            break
                    except json.JSONDecodeError:
                        continue

    def _convert_messages_to_prompt(self, messages: List[Message]) -> str:
        parts = []
        for msg in messages:
            role = msg.role.value if hasattr(msg.role, "value") else str(msg.role)
            label = {"system": "System", "user": "User", "assistant": "Assistant", "tool": "Tool"}.get(role, role)
            parts.append(f"{label}: {msg.content or ''}")
        parts.append("Assistant:")
        return "\n\n".join(parts)

    async def embed(self, text: str) -> List[float]:
        try:
            payload = {"model": "nomic-embed-text", "prompt": text}
            async with self._session.post(
                f"{self._base_url}/api/embeddings",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("embedding", [])
        except Exception as e:
            print(f"Erro ao gerar embedding: {e}")
        return []

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
        self._initialized = False


__all__ = ["OllamaEngine"]
