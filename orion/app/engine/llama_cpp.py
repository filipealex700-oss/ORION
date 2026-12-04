"""Engine para llama.cpp server (API compativel com OpenAI)."""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import aiohttp

from ..core.types import Message
from .base import BaseEngine


class LlamaCppEngine(BaseEngine):
    """Engine para llama.cpp server."""

    def __init__(self, config=None):
        super().__init__(config)
        self._session: Optional[aiohttp.ClientSession] = None

    @property
    def _base_url(self) -> str:
        url = getattr(self.config, "url", None) or "http://localhost:8080"
        return url.rstrip("/")

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._session = aiohttp.ClientSession()
        if not await self._check_server():
            await self._session.close()
            self._session = None
            raise ConnectionError(
                f"Servidor llama.cpp nao esta a correr em {self._base_url}"
            )
        self._initialized = True

    async def _check_server(self) -> bool:
        try:
            async with self._session.get(
                f"{self._base_url}/health",
                timeout=aiohttp.ClientTimeout(total=5),
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def generate(self, messages: List[Message], **kwargs) -> str:
        if not self._initialized:
            await self.initialize()

        start_time = time.time()
        openai_messages = self._convert_messages(messages)

        payload = {
            "model": getattr(self.config, "model", "") or "default",
            "messages": openai_messages,
            "temperature": kwargs.get(
                "temperature",
                getattr(self.config, "temperature", 0.7) if self.config else 0.7,
            ),
            "max_tokens": kwargs.get(
                "max_tokens",
                getattr(self.config, "max_tokens", 2048) if self.config else 2048,
            ),
            "top_p": kwargs.get("top_p", 0.9),
            "stream": False,
        }

        try:
            async with self._session.post(
                f"{self._base_url}/v1/chat/completions",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=180),
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise Exception(f"Erro llama.cpp: {resp.status} - {error_text}")

                data = await resp.json()
                response = data["choices"][0]["message"]["content"]

                usage = data.get("usage", {})
                prompt_tokens = usage.get("prompt_tokens", 0)
                completion_tokens = usage.get("completion_tokens", 0)

                latency = time.time() - start_time
                self._record_telemetry(prompt_tokens, completion_tokens, latency)

                return response
        except Exception as e:
            latency = time.time() - start_time
            self._record_telemetry(0, 0, latency, error=str(e))
            raise

    async def generate_stream(self, messages: List[Message], **kwargs):
        if not self._initialized:
            await self.initialize()

        openai_messages = self._convert_messages(messages)

        payload = {
            "model": getattr(self.config, "model", "") or "default",
            "messages": openai_messages,
            "temperature": kwargs.get(
                "temperature",
                getattr(self.config, "temperature", 0.7) if self.config else 0.7,
            ),
            "max_tokens": kwargs.get(
                "max_tokens",
                getattr(self.config, "max_tokens", 2048) if self.config else 2048,
            ),
            "top_p": kwargs.get("top_p", 0.9),
            "stream": True,
        }

        async with self._session.post(
            f"{self._base_url}/v1/chat/completions",
            json=payload,
            timeout=aiohttp.ClientTimeout(total=180),
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"Erro llama.cpp: {resp.status} - {error_text}")

            async for line in resp.content:
                line = line.decode("utf-8").strip()
                if line.startswith("data: "):
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        content = chunk["choices"][0]["delta"].get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue

    def _convert_messages(self, messages: List[Message]) -> List[Dict[str, Any]]:
        openai_messages = []
        for msg in messages:
            openai_msg = {
                "role": msg.role.value if hasattr(msg.role, "value") else str(msg.role),
                "content": msg.content or "",
            }
            if msg.name:
                openai_msg["name"] = msg.name
            if msg.tool_calls:
                openai_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments},
                    }
                    for tc in msg.tool_calls
                ]
            if msg.tool_call_id:
                openai_msg["tool_call_id"] = msg.tool_call_id
            openai_messages.append(openai_msg)
        return openai_messages

    async def embed(self, text: str) -> List[float]:
        raise NotImplementedError("Embeddings nao suportados por llama.cpp engine")

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
        self._initialized = False


__all__ = ["LlamaCppEngine"]
