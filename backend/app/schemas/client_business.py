"""Pydantic schemas for the client-business module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.client_business import ClientBusinessStatus


class ClientBusinessCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    industry_hint: str | None = None
    website_url: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


class ClientBusinessUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry_hint: str | None = None
    website_url: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    address_line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None
    status: ClientBusinessStatus | None = None
    reply_tone: str | None = None


class ClientBusinessResponse(BaseModel):
    id: int
    agency_id: int
    name: str
    industry_hint: str | None
    website_url: str | None
    phone: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str | None
    status: ClientBusinessStatus
    reply_tone: str | None
    created_at: datetime

    class Config:
        from_attributes = True
