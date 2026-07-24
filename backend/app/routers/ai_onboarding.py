"""AI onboarding assistant endpoints (Module 7).

Kept in its own router/file (rather than added to `app.routers.ai`) so this
module's endpoints don't collide with concurrent edits to the shared AI
audit-trail router.
"""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.ai_onboarding_draft import AiOnboardingDraft
from app.models.user import User
from app.schemas.ai_onboarding import AiOnboardingApproveRequest, AiOnboardingDraftResponse
from app.services import ai_onboarding_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai/onboarding", tags=["ai-onboarding"])


@router.post(
    "/generate", response_model=AiOnboardingDraftResponse, status_code=status.HTTP_201_CREATED
)
async def generate_draft(
    client_business_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AiOnboardingDraft:
    return await ai_onboarding_service.generate_draft(db, user, client_business_id)


@router.get("/drafts/{client_business_id}", response_model=list[AiOnboardingDraftResponse])
async def list_drafts(
    client_business_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AiOnboardingDraft]:
    return ai_onboarding_service.list_drafts(db, user, client_business_id)


@router.post("/drafts/{draft_id}/approve", response_model=AiOnboardingDraftResponse)
async def approve_draft(
    draft_id: int,
    data: AiOnboardingApproveRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AiOnboardingDraft:
    return ai_onboarding_service.approve_draft(db, user, draft_id, data)


@router.post("/drafts/{draft_id}/apply", response_model=AiOnboardingDraftResponse)
async def apply_draft(
    draft_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AiOnboardingDraft:
    return await ai_onboarding_service.apply_draft(db, user, draft_id)
