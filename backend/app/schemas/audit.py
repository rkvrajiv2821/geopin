"""Pydantic schemas for the AI profile audit module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.audit_report import AuditTrigger


class AuditReportResponse(BaseModel):
    id: int
    gbp_location_id: int
    overall_score: int | None
    category_breakdown: dict | None
    issues: list[dict] | None
    snapshot_data: dict | None
    ai_summary: str | None
    generated_at: datetime | None
    triggered_by: AuditTrigger
    ai_generation_log_id: int | None

    class Config:
        from_attributes = True
