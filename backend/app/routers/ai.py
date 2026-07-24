"""Endpoints for the shared AI provider layer.

Feature-specific endpoints (onboarding assistant, review responder, audit
insights) live in their own routers and are added by those modules — this
router only exposes the cross-feature audit trail.
"""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.ai import AiGenerationLogResponse
from app.services import ai_generation_log_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/generation-logs", response_model=list[AiGenerationLogResponse])
async def list_generation_logs(
    client_id: int | None = None,
    feature: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(
        require_role(UserRole.agency_owner, UserRole.agency_admin, UserRole.platform_admin)
    ),
) -> list[AiGenerationLogResponse]:
    """agency_owner/agency_admin see logs for their own agency;
    platform_admin sees logs across every agency."""
    logs = ai_generation_log_service.list_generation_logs(db, user, client_id, feature)
    return [AiGenerationLogResponse.model_validate(log) for log in logs]
