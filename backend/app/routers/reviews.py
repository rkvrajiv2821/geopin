"""Review + AI review-reply endpoints (Module 8).

Two routers are exposed from this file:
  - `router` (prefix "/reviews"): review reads/sync + the human
    edit/approve/reject/send reply workflow.
  - `ai_router` (prefix "/ai/reviews"): the AI draft-reply endpoint, kept
    under the `/ai/*` namespace alongside the other AI feature endpoints
    (mirrors how `app.routers.ai_onboarding` is kept separate from
    `app.routers.ai` to avoid colliding with concurrent edits to shared AI
    routers).
"""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_role
from app.database import get_db
from app.models.review import Review
from app.models.review_reply import ReviewReply
from app.models.user import User, UserRole
from app.schemas.review import ReviewReplyEditRequest, ReviewReplyResponse, ReviewResponse
from app.services import review_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reviews", tags=["reviews"])
ai_router = APIRouter(prefix="/ai/reviews", tags=["ai-reviews"])

_AGENCY_ROLES = (UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent)


def _build_review_response(db: Session, review: Review) -> ReviewResponse:
    """Manual join: `Review` has no ORM relationship to `ReviewReply`
    (review_reply.py declares the FK but no `relationship()`), so the
    nested `reply` field on `ReviewResponse` is populated here rather than
    via `from_attributes` alone."""
    reply = db.query(ReviewReply).filter(ReviewReply.review_id == review.id).first()
    response = ReviewResponse.model_validate(review)
    response.reply = ReviewReplyResponse.model_validate(reply) if reply is not None else None
    return response


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------
@router.get("", response_model=list[ReviewResponse])
async def list_reviews(
    location_id: int,
    status: str | None = None,
    sentiment: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ReviewResponse]:
    reviews = review_service.list_reviews(db, user, location_id, status, sentiment)
    return [_build_review_response(db, review) for review in reviews]


@router.get("/{review_id}", response_model=ReviewResponse)
async def get_review(
    review_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewResponse:
    review = review_service.get_review(db, user, review_id)
    return _build_review_response(db, review)


@router.post("/sync", response_model=list[ReviewResponse])
async def sync_reviews(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*_AGENCY_ROLES)),
) -> list[ReviewResponse]:
    reviews = await review_service.sync_reviews(db, user, location_id)
    return [_build_review_response(db, review) for review in reviews]


# ---------------------------------------------------------------------------
# Reply workflow (edit / approve / reject / send)
# ---------------------------------------------------------------------------
@router.put("/{review_id}/reply", response_model=ReviewReplyResponse)
async def edit_reply(
    review_id: int,
    data: ReviewReplyEditRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewReply:
    return review_service.edit_reply(db, user, review_id, data)


@router.post("/{review_id}/reply/approve", response_model=ReviewReplyResponse)
async def approve_reply(
    review_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewReply:
    return review_service.approve_reply(db, user, review_id)


@router.post("/{review_id}/reply/reject", response_model=ReviewReplyResponse)
async def reject_reply(
    review_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewReply:
    return review_service.reject_reply(db, user, review_id)


@router.post("/{review_id}/reply/send", response_model=ReviewReplyResponse)
async def send_reply(
    review_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*_AGENCY_ROLES)),
) -> ReviewReply:
    return await review_service.send_reply(db, user, review_id)


# ---------------------------------------------------------------------------
# AI draft-reply
# ---------------------------------------------------------------------------
@ai_router.post("/{review_id}/draft-reply", response_model=ReviewReplyResponse)
async def draft_reply(
    review_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ReviewReply:
    return await review_service.draft_reply(db, user, review_id)
