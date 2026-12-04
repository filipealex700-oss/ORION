"""Engine para OpenAI API."""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

import aiohttp

from ..core.types import Message
from .base import BaseEngine


class OpenAIEngine(BaseEngine):
    """Engine para OpenAI API."""

    def __init__(self, config=None):
        super().__init__(config)
        self._session: Optional[aiohttp.ClientSession] = None

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._session = aiohttp.ClientSession()
        self._initialized = True

    async def generate(self, messages: List[Message], **kwargs) -> str:
        if not self._initialized:
            await self.initialize()

        start_time = time.time()
        openai_messages = self._convert_messages(messages)

        headers = {
            "Authorization": f"Bearer {getattr(self.config, 'api_key', '')}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": getattr(self.config, "model", "") or "gpt-4o-mini",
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
        }

        try:
            async with self._session.post(
                "https://api.openai.com/v1/chat/completions",
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=120),
            ) as resp:
                if resp.status != 200:
                    error_text = await resp.text()
                    raise Exception(f"Erro OpenAI: {resp.status} - {error_text}")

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

        headers = {
            "Authorization": f"Bearer {getattr(self.config, 'api_key', '')}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": getattr(self.config, "model", "") or "gpt-4o-mini",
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
            "https://api.openai.com/v1/chat/completions",
            json=payload,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=120),
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"Erro OpenAI: {resp.status} - {error_text}")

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
        try:
            headers = {
                "Authorization": f"Bearer {getattr(self.config, 'api_key', '')}",
                "Content-Type": "application/json",
            }
            payload = {"model": "text-embedding-3-small", "input": text}
            async with self._session.post(
                "https://api.openai.com/v1/embeddings",
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data["data"][0]["embedding"]
        except Exception as e:
            print(f"Erro ao gerar embedding: {e}")
        return []

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
        self._initialized = False


__all__ = ["OpenAIEngine"]
