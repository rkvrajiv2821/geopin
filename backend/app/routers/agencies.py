"""Agency profile + staff-management endpoints."""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_agency_user, get_current_user, require_role
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.agency import (
    AgencyResponse,
    AgencyUpdateRequest,
    StaffInviteRequest,
    StaffResponse,
    StaffRoleUpdateRequest,
)
from app.services import agency_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/agencies", tags=["agencies"])


@router.get("/{agency_id}", response_model=AgencyResponse)
async def get_agency(
    agency_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AgencyResponse:
    """Agency roles may fetch their own agency; platform_admin may fetch any."""
    agency = agency_service.get_agency(db, agency_id, user)
    return AgencyResponse.model_validate(agency)


@router.put("/{agency_id}", response_model=AgencyResponse)
async def update_agency(
    agency_id: int,
    data: AgencyUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin)),
) -> AgencyResponse:
    agency = agency_service.update_agency(db, agency_id, data, user)
    return AgencyResponse.model_validate(agency)


@router.delete("/{agency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_agency(
    agency_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner)),
) -> None:
    agency_service.soft_delete_agency(db, agency_id, user)


@router.get("/{agency_id}/users", response_model=list[StaffResponse])
async def list_agency_staff(
    agency_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_agency_user),
) -> list[StaffResponse]:
    staff = agency_service.list_agency_staff(db, agency_id, user)
    return [StaffResponse.model_validate(member) for member in staff]


@router.post(
    "/{agency_id}/users/invite", response_model=StaffResponse, status_code=status.HTTP_201_CREATED
)
async def invite_staff(
    agency_id: int,
    data: StaffInviteRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin)),
) -> StaffResponse:
    staff = agency_service.invite_staff(db, agency_id, data, user)
    return StaffResponse.model_validate(staff)


@router.put("/{agency_id}/users/{user_id}/role", response_model=StaffResponse)
async def update_staff_role(
    agency_id: int,
    user_id: int,
    data: StaffRoleUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin)),
) -> StaffResponse:
    staff = agency_service.update_staff_role(db, agency_id, user_id, data.role, user)
    return StaffResponse.model_validate(staff)


@router.delete("/{agency_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_staff(
    agency_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin)),
) -> None:
    agency_service.remove_staff(db, agency_id, user_id, user)
