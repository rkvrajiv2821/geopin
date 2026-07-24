"""Business logic for Module 8: the AI review responder.

Two distinct trust levels live in this module:

  - Sentiment tagging (`classify_sentiment`) is a pure, deterministic,
    free/fast function — no AI provider call, no approval workflow. It runs
    inline during `sync_reviews` so ingest stays cheap.
  - Reply drafting (`draft_reply`) calls the AI provider layer via
    `call_ai_and_log` (so every attempt is audited per the PRP contract),
    and the resulting draft is never auto-sent — it must pass through the
    pending_approval -> approved -> sent workflow, with a human able to
    edit/reject at any point.

Unlike `app.services.gbp_sync`, which tolerates per-location Google API
failures silently (it's invoked from a best-effort background-ish path),
`sync_reviews` is a direct user-triggered action: a Google API failure here
is surfaced to the caller as a clean `AppException` (502) rather than
silently returning stale data.
"""

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.ai.prompts import review_reply_prompt
from app.auth.dependencies import assert_client_business_access
from app.config import settings
from app.exceptions import AppException, ConflictError, NotFoundError
from app.integrations import google_business
from app.models.ai_generation_log import AiFeature
from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation
from app.models.review import Review, ReviewSentiment
from app.models.review_reply import ReviewReply, ReviewReplyAuthor, ReviewReplyStatus
from app.models.user import User, UserRole
from app.schemas.review import ReviewReplyEditRequest
from app.services import gbp_oauth_service
from app.services.ai_logging import call_ai_and_log
from app.services.rate_limiter import check_ai_rate_limit

logger = logging.getLogger(__name__)

_AGENCY_ROLES = {UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent}

# Google's documented `starRating` enum (legacy My Business v4 Review
# resource) — see app.integrations.google_business module docstring for the
# ASSUMPTION note on this shape.
_STAR_RATING_MAP = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5}

_ERROR_MESSAGE_MAX_LEN = 2000


class AiGenerationParseError(AppException):
    """502 — the AI provider returned content that could not be parsed as
    the JSON shape the review-reply prompt contract requires."""

    def __init__(self, message: str = "AI returned malformed content"):
        super().__init__(message, "AI_PARSE_ERROR", 502)


class ForbiddenError(AppException):
    """403 — authenticated, but not permitted to perform this action.

    Mirrors `app.services.client_service.ForbiddenError`; kept as a local
    definition so this module has no cross-dependency on client_service.
    """

    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, "FORBIDDEN", 403)


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------
def classify_sentiment(rating: int) -> ReviewSentiment:
    """Deterministic rating -> sentiment mapping. No AI call — keeps ingest
    fast/free. rating>=4 -> positive, rating==3 -> neutral, rating<=2 ->
    negative."""
    if rating >= 4:
        return ReviewSentiment.positive
    if rating == 3:
        return ReviewSentiment.neutral
    return ReviewSentiment.negative


def _extract_rating(raw_review: dict) -> int | None:
    star_rating = raw_review.get("starRating")
    if isinstance(star_rating, str):
        mapped = _STAR_RATING_MAP.get(star_rating.upper())
        if mapped is not None:
            return mapped
    raw_rating = raw_review.get("rating")
    if isinstance(raw_rating, int):
        return raw_rating
    return None


def _extract_review_time(raw_review: dict) -> datetime | None:
    raw_time = raw_review.get("createTime") or raw_review.get("updateTime")
    if not raw_time or not isinstance(raw_time, str):
        return None
    try:
        return datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
    except ValueError:
        return None


def _extract_google_review_id(raw_review: dict) -> str | None:
    # Prefer the full resource name (mirrors how google_location_id stores
    # the full "locations/{id}" path elsewhere in this codebase) since
    # send_reply needs the full path to call reply_to_review.
    return raw_review.get("name") or raw_review.get("reviewId")


# ---------------------------------------------------------------------------
# Tenant-scoped lookups
# ---------------------------------------------------------------------------
def _get_gbp_location_or_404(db: Session, gbp_location_id: int) -> GbpLocation:
    location = db.query(GbpLocation).filter(GbpLocation.id == gbp_location_id).first()
    if location is None:
        raise NotFoundError("GBP location")
    return location


def _get_client_business_or_404(db: Session, client_business_id: int) -> ClientBusiness:
    client_business = (
        db.query(ClientBusiness).filter(ClientBusiness.id == client_business_id).first()
    )
    if client_business is None:
        raise NotFoundError("Client business")
    return client_business


def _assert_access_to_location(db: Session, user: User, location: GbpLocation) -> ClientBusiness:
    client_business = _get_client_business_or_404(db, location.client_business_id)
    assert_client_business_access(user, client_business)
    return client_business


def _get_review_or_404(db: Session, review_id: int) -> Review:
    review = db.query(Review).filter(Review.id == review_id).first()
    if review is None:
        raise NotFoundError("Review")
    return review


def _assert_access_to_review(
    db: Session, user: User, review: Review
) -> tuple[GbpLocation, ClientBusiness]:
    location = _get_gbp_location_or_404(db, review.gbp_location_id)
    client_business = _assert_access_to_location(db, user, location)
    return location, client_business


def _get_reply_or_404(db: Session, review_id: int) -> ReviewReply:
    reply = db.query(ReviewReply).filter(ReviewReply.review_id == review_id).first()
    if reply is None:
        raise NotFoundError("Review reply")
    return reply


# ---------------------------------------------------------------------------
# Sync
# ---------------------------------------------------------------------------
async def sync_reviews(db: Session, current_user: User, gbp_location_id: int) -> list[Review]:
    """Pull the latest reviews from Google for `gbp_location_id` and upsert
    them, matched on the (gbp_location_id, google_review_id) unique
    constraint — mirrors `gbp_sync.discover_and_link_locations`'s upsert
    style.

    Unlike gbp_sync's tolerant per-location sync, this is a direct
    user-triggered action: any Google API failure is surfaced to the caller
    as a 502 `AppException`, not swallowed.
    """
    location = _get_gbp_location_or_404(db, gbp_location_id)
    _assert_access_to_location(db, current_user, location)

    try:
        access_token = await gbp_oauth_service.get_valid_access_token(
            db, location.client_business_id
        )
        raw_reviews = await google_business.list_reviews(
            access_token, location.google_account_id, location.google_location_id
        )
    except AppException:
        raise
    except Exception as exc:
        logger.error(
            "Review sync failed for gbp_location_id=%s: %s", gbp_location_id, exc, exc_info=True
        )
        raise AppException(
            "Failed to sync reviews from Google Business Profile",
            "GBP_REVIEW_SYNC_FAILED",
            502,
        ) from exc

    now = datetime.now(timezone.utc)
    synced: list[Review] = []

    for raw_review in raw_reviews:
        google_review_id = _extract_google_review_id(raw_review)
        if not google_review_id:
            logger.warning(
                "Skipping a Google review with no id for gbp_location_id=%s", gbp_location_id
            )
            continue

        rating = _extract_rating(raw_review)
        reviewer = raw_review.get("reviewer") or {}

        fields = {
            "reviewer_name": reviewer.get("displayName"),
            "reviewer_photo_url": reviewer.get("profilePhotoUrl"),
            "rating": rating,
            "comment": raw_review.get("comment"),
            "review_time": _extract_review_time(raw_review),
            "sentiment": classify_sentiment(rating) if rating is not None else None,
            "synced_at": now,
        }

        existing = (
            db.query(Review)
            .filter(
                Review.gbp_location_id == location.id,
                Review.google_review_id == google_review_id,
            )
            .first()
        )

        if existing is not None:
            for field, value in fields.items():
                setattr(existing, field, value)
            synced.append(existing)
        else:
            new_review = Review(
                gbp_location_id=location.id,
                google_review_id=google_review_id,
                **fields,
            )
            db.add(new_review)
            synced.append(new_review)

    db.commit()
    for review in synced:
        db.refresh(review)

    logger.info("Synced %d review(s) for gbp_location_id=%s", len(synced), gbp_location_id)
    return synced


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------
def list_reviews(
    db: Session,
    current_user: User,
    gbp_location_id: int,
    status: str | None,
    sentiment: str | None,
) -> list[Review]:
    location = _get_gbp_location_or_404(db, gbp_location_id)
    _assert_access_to_location(db, current_user, location)

    query = db.query(Review).filter(Review.gbp_location_id == gbp_location_id)

    if sentiment is not None:
        try:
            sentiment_enum = ReviewSentiment(sentiment)
        except ValueError as exc:
            raise AppException(
                f"Invalid sentiment filter: {sentiment}", "INVALID_SENTIMENT", 400
            ) from exc
        query = query.filter(Review.sentiment == sentiment_enum)

    if status is not None:
        try:
            status_enum = ReviewReplyStatus(status)
        except ValueError as exc:
            raise AppException(f"Invalid status filter: {status}", "INVALID_STATUS", 400) from exc
        query = query.join(ReviewReply, ReviewReply.review_id == Review.id).filter(
            ReviewReply.status == status_enum
        )

    return query.order_by(Review.review_time.desc()).all()


def get_review(db: Session, current_user: User, review_id: int) -> Review:
    review = _get_review_or_404(db, review_id)
    _assert_access_to_review(db, current_user, review)
    return review


# ---------------------------------------------------------------------------
# AI draft + human approval workflow
# ---------------------------------------------------------------------------
async def draft_reply(db: Session, current_user: User, review_id: int) -> ReviewReply:
    review = _get_review_or_404(db, review_id)
    _location, client_business = _assert_access_to_review(db, current_user, review)

    check_ai_rate_limit(current_user.agency_id)

    system, user_prompt = review_reply_prompt(
        review.reviewer_name,
        review.rating,
        review.comment,
        client_business.reply_tone or "friendly",
    )

    content, log = await call_ai_and_log(
        db,
        agency_id=current_user.agency_id,
        client_business_id=client_business.id,
        user_id=current_user.id,
        feature=AiFeature.review_reply,
        system=system,
        prompt=user_prompt,
        model=settings.AI_MODEL_REVIEW_REPLY,
    )

    try:
        raw = json.loads(content)
        reply_text = raw["reply"]
        if not isinstance(reply_text, str) or not reply_text.strip():
            raise ValueError("'reply' must be a non-empty string")
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        logger.warning(
            "AI review-reply generation returned malformed content for review_id=%s "
            "(ai_generation_log_id=%s): %s",
            review_id,
            log.id,
            exc,
        )
        raise AiGenerationParseError() from exc

    existing = db.query(ReviewReply).filter(ReviewReply.review_id == review_id).first()

    if existing is not None:
        if existing.status in (
            ReviewReplyStatus.pending_approval,
            ReviewReplyStatus.approved,
            ReviewReplyStatus.sent,
        ):
            raise ConflictError("A reply already exists for this review")
        existing.draft_text = reply_text
        existing.edited_text = None
        existing.final_text = None
        existing.status = ReviewReplyStatus.pending_approval
        existing.drafted_by = ReviewReplyAuthor.ai
        existing.ai_generation_log_id = log.id
        existing.error_message = None
        reply = existing
    else:
        reply = ReviewReply(
            review_id=review_id,
            draft_text=reply_text,
            status=ReviewReplyStatus.pending_approval,
            drafted_by=ReviewReplyAuthor.ai,
            ai_generation_log_id=log.id,
        )
        db.add(reply)

    db.commit()
    db.refresh(reply)
    logger.info("Drafted AI reply id=%s for review_id=%s", reply.id, review_id)
    return reply


def edit_reply(
    db: Session, current_user: User, review_id: int, data: ReviewReplyEditRequest
) -> ReviewReply:
    review = _get_review_or_404(db, review_id)
    _assert_access_to_review(db, current_user, review)
    reply = _get_reply_or_404(db, review_id)

    reply.edited_text = data.edited_text
    db.commit()
    db.refresh(reply)
    return reply


def approve_reply(db: Session, current_user: User, review_id: int) -> ReviewReply:
    review = _get_review_or_404(db, review_id)
    _assert_access_to_review(db, current_user, review)
    reply = _get_reply_or_404(db, review_id)

    if reply.status != ReviewReplyStatus.pending_approval:
        raise ConflictError("Reply must be pending approval before it can be approved")

    reply.status = ReviewReplyStatus.approved
    reply.approved_by_user_id = current_user.id
    reply.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(reply)
    logger.info("Approved review reply id=%s by user_id=%s", reply.id, current_user.id)
    return reply


def reject_reply(db: Session, current_user: User, review_id: int) -> ReviewReply:
    review = _get_review_or_404(db, review_id)
    _assert_access_to_review(db, current_user, review)
    reply = _get_reply_or_404(db, review_id)

    reply.status = ReviewReplyStatus.rejected
    db.commit()
    db.refresh(reply)
    logger.info("Rejected review reply id=%s by user_id=%s", reply.id, current_user.id)
    return reply


# ---------------------------------------------------------------------------
# Send to Google
# ---------------------------------------------------------------------------
async def send_reply(db: Session, current_user: User, review_id: int) -> ReviewReply:
    review = _get_review_or_404(db, review_id)
    location, _client_business = _assert_access_to_review(db, current_user, review)

    if current_user.role not in _AGENCY_ROLES:
        raise ForbiddenError("Only agency staff may send a review reply")

    reply = _get_reply_or_404(db, review_id)
    if reply.status != ReviewReplyStatus.approved:
        raise ConflictError("Reply must be approved before sending")

    final_text = reply.edited_text or reply.draft_text

    try:
        access_token = await gbp_oauth_service.get_valid_access_token(
            db, location.client_business_id
        )
        await google_business.reply_to_review(access_token, review.google_review_id, final_text)
    except Exception as exc:
        logger.error(
            "Failed to send review reply id=%s for review_id=%s: %s",
            reply.id,
            review_id,
            exc,
            exc_info=True,
        )
        reply.status = ReviewReplyStatus.failed
        reply.error_message = str(exc)[:_ERROR_MESSAGE_MAX_LEN]
        db.commit()
        db.refresh(reply)
        raise AppException(
            "Failed to send reply to Google Business Profile — reply marked failed, you can retry",
            "GBP_REVIEW_REPLY_SEND_FAILED",
            502,
        ) from exc

    reply.final_text = final_text
    reply.status = ReviewReplyStatus.sent
    reply.sent_at = datetime.now(timezone.utc)
    reply.google_reply_synced = True
    review.is_replied = True
    db.commit()
    db.refresh(reply)
    logger.info("Sent review reply id=%s for review_id=%s", reply.id, review_id)
    return reply
