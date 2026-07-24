"""Anthropic adapter for the AI provider layer."""

import time

import anthropic

from app.ai.client import AIResult
from app.config import settings

_MAX_TOKENS = 2048


class AnthropicAIClient:
    """`AIClient` implementation backed by the Anthropic Messages API."""

    def __init__(self) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    async def generate(self, system: str, prompt: str, model: str) -> AIResult:
        start = time.monotonic()
        response = await self._client.messages.create(
            model=model,
            system=system,
            max_tokens=_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
        latency_ms = int((time.monotonic() - start) * 1000)

        content = response.content[0].text
        tokens_used = response.usage.input_tokens + response.usage.output_tokens

        return AIResult(
            content=content,
            provider="anthropic",
            model=model,
            tokens_used=tokens_used,
            latency_ms=latency_ms,
        )
