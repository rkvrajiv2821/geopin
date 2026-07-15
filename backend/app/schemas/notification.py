"""Pydantic schemas for the notifications module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.notification import NotificationType


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    agency_id: int | None
    type: NotificationType
    title: str | None
    message: str | None
    link_url: str | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True
