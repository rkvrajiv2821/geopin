"""OpenAI adapter for the AI provider layer."""

import time

import openai

from app.ai.client import AIResult
from app.config import settings


class OpenAIAIClient:
    """`AIClient` implementation backed by the OpenAI Chat Completions API."""

    def __init__(self) -> None:
        self._client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    async def generate(self, system: str, prompt: str, model: str) -> AIResult:
        start = time.monotonic()
        response = await self._client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        )
        latency_ms = int((time.monotonic() - start) * 1000)

        content = response.choices[0].message.content
        tokens_used = response.usage.total_tokens if response.usage else None

        return AIResult(
            content=content,
            provider="openai",
            model=model,
            tokens_used=tokens_used,
            latency_ms=latency_ms,
        )
