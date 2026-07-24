"""Pydantic schemas for the review + AI review-reply module (Module 8)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.review import ReviewSentiment
from app.models.review_reply import ReviewReplyAuthor, ReviewReplyStatus


class ReviewReplyResponse(BaseModel):
    id: int
    review_id: int
    draft_text: str | None
    edited_text: str | None
    final_text: str | None
    status: ReviewReplyStatus
    drafted_by: ReviewReplyAuthor
    approved_by_user_id: int | None
    approved_at: datetime | None
    sent_at: datetime | None
    google_reply_synced: bool
    ai_generation_log_id: int | None
    error_message: str | None
    created_at: datetime

    class Config:
        from_attributes = True


class ReviewResponse(BaseModel):
    id: int
    gbp_location_id: int
    google_review_id: str | None
    reviewer_name: str | None
    reviewer_photo_url: str | None
    rating: int | None
    comment: str | None
    review_time: datetime | None
    sentiment: ReviewSentiment | None
    sentiment_score: float | None
    tags: list[str] | None
    is_replied: bool
    synced_at: datetime | None
    created_at: datetime
    # Not a model attribute — populated via a manual join at the router
    # layer (ReviewReply has no ORM relationship declared on Review), so
    # `from_attributes` alone won't fill this in.
    reply: ReviewReplyResponse | None = None

    class Config:
        from_attributes = True


class ReviewReplyEditRequest(BaseModel):
    edited_text: str = Field(..., min_length=1)
