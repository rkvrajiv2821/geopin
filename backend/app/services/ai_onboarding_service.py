"""Business logic for the AI onboarding assistant (Module 7).

Generates a draft GBP description/categories/Q&A set for a client business
via the shared AI provider layer, lets an agency user review/edit/approve
it, and (once approved) pushes the approved content to the client's primary
Google Business Profile location.

Per the PRP constraint that AI output must never be trusted blindly: the
raw content string returned by `call_ai_and_log` is parsed as JSON and
validated against a local Pydantic schema before anything is persisted —
malformed model output is rejected (`AiGenerationParseError`), not stored.
"""

import json
import logging
from datetime import datetime, timezone

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.ai.prompts import onboarding_prompt
from app.auth.dependencies import assert_client_business_access
from app.config import settings
from app.exceptions import AppException, ConflictError, NotFoundError
from app.integrations.google_business import update_location_profile
from app.models.ai_generation_log import AiFeature
from app.models.ai_onboarding_draft import AiOnboardingDraft, AiOnboardingDraftStatus
from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation
from app.models.user import User, UserRole
from app.schemas.ai_onboarding import AiOnboardingApproveRequest
from app.services import gbp_oauth_service
from app.services.ai_logging import call_ai_and_log
from app.services.rate_limiter import check_ai_rate_limit

logger = logging.getLogger(__name__)

_AGENCY_ROLES = {UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent}


class AiGenerationParseError(AppException):
    """502 — the AI provider returned content that could not be parsed as
    the JSON shape the onboarding prompt contract requires."""

    def __init__(self, message: str = "AI returned malformed content"):
        super().__init__(message, "AI_PARSE_ERROR", 502)


class ForbiddenError(AppException):
    """403 — authenticated, but not permitted to perform this action.

    Mirrors `app.services.client_service.ForbiddenError`; kept as a local
    definition so this module has no cross-dependency on client_service.
    """

    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, "FORBIDDEN", 403)


class _QnaItem(BaseModel):
    question: str
    answer: str


class _OnboardingGenerationSchema(BaseModel):
    """Validates the parsed JSON content from the onboarding AI call before
    it is trusted enough to persist."""

    description: str
    categories: list[str]
    qna: list[_QnaItem]


def _get_client_business_or_404(db: Session, client_business_id: int) -> ClientBusiness:
    client_business = (
        db.query(ClientBusiness).filter(ClientBusiness.id == client_business_id).first()
    )
    if client_business is None:
        raise NotFoundError("Client business")
    return client_business


def _get_draft_or_404(db: Session, draft_id: int) -> AiOnboardingDraft:
    draft = db.query(AiOnboardingDraft).filter(AiOnboardingDraft.id == draft_id).first()
    if draft is None:
        raise NotFoundError("AI onboarding draft")
    return draft


async def generate_draft(
    db: Session, current_user: User, client_business_id: int
) -> AiOnboardingDraft:
    client_business = _get_client_business_or_404(db, client_business_id)
    assert_client_business_access(current_user, client_business)

    check_ai_rate_limit(current_user.agency_id)

    input_summary = {
        "business_name": client_business.name,
        "website_url": client_business.website_url,
        "industry_hint": client_business.industry_hint,
    }
    system, user_prompt = onboarding_prompt(
        client_business.name, client_business.website_url, client_business.industry_hint
    )

    content, log = await call_ai_and_log(
        db,
        agency_id=current_user.agency_id,
        client_business_id=client_business_id,
        user_id=current_user.id,
        feature=AiFeature.onboarding_description,
        system=system,
        prompt=user_prompt,
        model=settings.AI_MODEL_ONBOARDING,
    )

    try:
        raw = json.loads(content)
        parsed = _OnboardingGenerationSchema.model_validate(raw)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        logger.warning(
            "AI onboarding generation returned malformed content for "
            "client_business_id=%s (ai_generation_log_id=%s): %s",
            client_business_id,
            log.id,
            exc,
        )
        raise AiGenerationParseError() from exc

    draft = AiOnboardingDraft(
        client_business_id=client_business_id,
        input_summary=input_summary,
        generated_description=parsed.description,
        generated_categories=parsed.categories,
        generated_qna=[qna.model_dump() for qna in parsed.qna],
        status=AiOnboardingDraftStatus.draft,
        ai_generation_log_id=log.id,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    logger.info(
        "Generated AI onboarding draft id=%s for client_business_id=%s", draft.id, client_business_id
    )
    return draft


def list_drafts(db: Session, current_user: User, client_business_id: int) -> list[AiOnboardingDraft]:
    client_business = _get_client_business_or_404(db, client_business_id)
    assert_client_business_access(current_user, client_business)

    return (
        db.query(AiOnboardingDraft)
        .filter(AiOnboardingDraft.client_business_id == client_business_id)
        .order_by(AiOnboardingDraft.created_at.desc())
        .all()
    )


def approve_draft(
    db: Session, current_user: User, draft_id: int, data: AiOnboardingApproveRequest
) -> AiOnboardingDraft:
    draft = _get_draft_or_404(db, draft_id)
    client_business = _get_client_business_or_404(db, draft.client_business_id)
    assert_client_business_access(current_user, client_business)

    if draft.status != AiOnboardingDraftStatus.draft:
        raise ConflictError("Draft is not in draft status")

    if data.edited_description is not None:
        draft.generated_description = data.edited_description
    if data.edited_categories is not None:
        draft.generated_categories = data.edited_categories
    if data.edited_qna is not None:
        draft.generated_qna = data.edited_qna

    draft.status = AiOnboardingDraftStatus.approved
    draft.reviewed_by_user_id = current_user.id
    draft.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(draft)
    logger.info("Approved AI onboarding draft id=%s by user_id=%s", draft.id, current_user.id)
    return draft


async def apply_draft(db: Session, current_user: User, draft_id: int) -> AiOnboardingDraft:
    draft = _get_draft_or_404(db, draft_id)
    client_business = _get_client_business_or_404(db, draft.client_business_id)
    assert_client_business_access(current_user, client_business)

    if current_user.role not in _AGENCY_ROLES:
        raise ForbiddenError("Only agency staff may apply an onboarding draft to Google")

    if draft.status != AiOnboardingDraftStatus.approved:
        raise ConflictError("Draft must be approved before it can be applied")

    primary_location = (
        db.query(GbpLocation)
        .filter(
            GbpLocation.client_business_id == client_business.id,
            GbpLocation.is_primary.is_(True),
        )
        .first()
    )
    if primary_location is None:
        raise NotFoundError("Primary GBP location")

    access_token = await gbp_oauth_service.get_valid_access_token(db, client_business.id)

    try:
        await update_location_profile(
            access_token,
            primary_location.google_location_id,
            draft.generated_description,
            draft.generated_categories or [],
        )
    except AppException:
        raise
    except Exception as exc:
        logger.error(
            "Failed to push AI onboarding draft id=%s to Google for "
            "client_business_id=%s: %s",
            draft.id,
            client_business.id,
            exc,
            exc_info=True,
        )
        raise AppException(
            "Failed to push content to Google — draft remains approved, you can retry apply",
            "GBP_PUSH_FAILED",
            502,
        ) from exc

    draft.status = AiOnboardingDraftStatus.applied
    db.commit()
    db.refresh(draft)
    logger.info(
        "Applied AI onboarding draft id=%s to GBP location id=%s", draft.id, primary_location.id
    )
    return draft
