"""Pydantic schemas for the GBP OAuth + sync module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.gbp_location import GbpSyncStatus, GbpVerificationStatus


class GbpLocationResponse(BaseModel):
    id: int
    client_business_id: int
    google_location_id: str | None
    google_account_id: str | None
    place_id: str | None
    business_name: str | None
    primary_category: str | None
    additional_categories: list[str] | None
    verification_status: GbpVerificationStatus
    is_primary: bool
    sync_status: GbpSyncStatus
    last_synced_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


class GbpLocationUpdateRequest(BaseModel):
    """Local-only metadata edits — does not push changes back to Google."""

    business_name: str | None = Field(default=None, min_length=1, max_length=200)
    primary_category: str | None = None
    additional_categories: list[str] | None = None


class GbpOAuthConnectResponse(BaseModel):
    authorization_url: str
