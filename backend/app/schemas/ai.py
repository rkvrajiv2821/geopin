"""Pydantic schemas for the AI provider layer."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.ai_generation_log import AiFeature, AiGenerationStatus


class AiGenerationLogResponse(BaseModel):
    id: int
    agency_id: int
    client_business_id: int | None
    user_id: int | None
    feature: AiFeature
    provider: str | None
    model: str | None
    prompt_version: str | None
    input_payload: dict[str, Any] | None
    output_payload: dict[str, Any] | None
    tokens_used: int | None
    latency_ms: int | None
    status: AiGenerationStatus
    error_message: str | None
    created_at: datetime

    class Config:
        from_attributes = True
