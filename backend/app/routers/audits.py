"""AI Profile Audit & Insights endpoints (Module 9).

Two routers are exposed from this file:
  - `router` (`/audits/*`) — deterministic audit CRUD (run/list/latest/get).
  - `ai_audits_router` (`/ai/audits/*`) — kept on a separate prefix so it
    lives under the shared `/ai/*` namespace without colliding with the
    `ai` router other agents own.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.audit_report import AuditReport
from app.models.user import User
from app.schemas.audit import AuditReportResponse
from app.services import audit_service

router = APIRouter(prefix="/audits", tags=["audits"])
ai_audits_router = APIRouter(prefix="/ai/audits", tags=["ai-audits"])


@router.post(
    "/{location_id}/run", response_model=AuditReportResponse, status_code=status.HTTP_201_CREATED
)
async def run_audit(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AuditReport:
    return await audit_service.run_audit(db, user, location_id)


@router.get("/{location_id}", response_model=list[AuditReportResponse])
async def list_audits(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AuditReport]:
    return audit_service.list_audits(db, user, location_id)


@router.get("/{location_id}/latest", response_model=AuditReportResponse)
async def get_latest_audit(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AuditReport:
    return audit_service.get_latest_audit(db, user, location_id)


@router.get("/reports/{id}", response_model=AuditReportResponse)
async def get_audit_report(
    id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AuditReport:
    return audit_service.get_audit_report(db, user, id)


@ai_audits_router.post("/{location_id}/generate-insights", response_model=AuditReportResponse)
async def generate_insights(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AuditReport:
    return await audit_service.regenerate_ai_insights(db, user, location_id)
