"""Provider-agnostic AI client interface + factory.

Feature services never import `AnthropicAIClient` / `OpenAIAIClient`
directly — they call `get_ai_client()` (usually indirectly, via
`app.services.ai_logging.call_ai_and_log`) so the active provider is a
config-driven decision in one place.
"""

from typing import Protocol

from pydantic import BaseModel

from app.config import settings


class AIResult(BaseModel):
    content: str  # raw text/JSON string returned by the model
    provider: str
    model: str
    tokens_used: int | None = None
    latency_ms: int | None = None


class AIClient(Protocol):
    async def generate(self, system: str, prompt: str, model: str) -> AIResult: ...


def get_ai_client(provider: str | None = None) -> AIClient:
    """Factory. Uses settings.AI_PROVIDER if provider not given."""
    resolved_provider = provider or settings.AI_PROVIDER

    if resolved_provider == "anthropic":
        from app.ai.anthropic_adapter import AnthropicAIClient

        return AnthropicAIClient()

    if resolved_provider == "openai":
        from app.ai.openai_adapter import OpenAIAIClient

        return OpenAIAIClient()

    raise ValueError(f"Unrecognized AI provider: {resolved_provider!r}")
