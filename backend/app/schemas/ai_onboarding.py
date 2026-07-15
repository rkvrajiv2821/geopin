"""Pydantic schemas for the AI onboarding assistant module."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.ai_onboarding_draft import AiOnboardingDraftStatus


class AiOnboardingGenerateRequest(BaseModel):
    """Empty body — `client_business_id` is supplied via the query string on
    the generate endpoint. Reserved for future generation-time overrides."""


class AiOnboardingDraftResponse(BaseModel):
    id: int
    client_business_id: int
    input_summary: dict[str, Any] | None
    generated_description: str | None
    generated_categories: list[str] | None
    generated_qna: list[dict[str, Any]] | None
    status: AiOnboardingDraftStatus
    reviewed_by_user_id: int | None
    reviewed_at: datetime | None
    ai_generation_log_id: int | None
    created_at: datetime

    class Config:
        from_attributes = True


class AiOnboardingApproveRequest(BaseModel):
    """Optional human edits applied to the draft's generated content at
    approve time — if provided, these overwrite the AI-generated fields
    before the draft is marked approved."""

    edited_description: str | None = None
    edited_categories: list[str] | None = None
    edited_qna: list[dict[str, Any]] | None = None
