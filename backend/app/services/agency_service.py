"""Business logic for agency profile management and staff administration."""

import logging
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.auth.jwt import hash_password
from app.exceptions import ConflictError, NotFoundError, TenantMismatchError
from app.models.agency import Agency
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.agency import AgencyUpdateRequest, StaffInviteRequest

logger = logging.getLogger(__name__)


def _assert_same_agency(acting_user: User, agency_id: int) -> None:
    """Every agency/staff-management function must confine the acting user
    to their own tenant, unless they're a platform_admin (who can act on
    any agency)."""
    if acting_user.role == UserRole.platform_admin:
        return
    if acting_user.agency_id != agency_id:
        raise TenantMismatchError()


def get_agency(db: Session, agency_id: int, acting_user: User) -> Agency:
    """Fetch an agency by id. `acting_user` must belong to this agency
    (any agency role) or be a platform_admin."""
    _assert_same_agency(acting_user, agency_id)
    agency = db.query(Agency).filter(Agency.id == agency_id).first()
    if agency is None:
        raise NotFoundError("Agency")
    return agency


def update_agency(db: Session, agency_id: int, data: AgencyUpdateRequest, acting_user: User) -> Agency:
    agency = get_agency(db, agency_id, acting_user)

    update_fields = data.model_dump(exclude_unset=True)
    for field, value in update_fields.items():
        setattr(agency, field, value)

    db.commit()
    db.refresh(agency)
    return agency


def soft_delete_agency(db: Session, agency_id: int, acting_user: User) -> None:
    agency = get_agency(db, agency_id, acting_user)
    agency.is_active = False
    db.commit()


def list_agency_staff(db: Session, agency_id: int, acting_user: User) -> list[User]:
    _assert_same_agency(acting_user, agency_id)
    return db.query(User).filter(User.agency_id == agency_id).all()


def invite_staff(db: Session, agency_id: int, data: StaffInviteRequest, invited_by: User) -> User:
    """Create a new staff User under `agency_id`.

    MVP NOTE: there is no "invite accept" email flow yet — this generates a
    random temporary password (via `secrets.token_urlsafe`) and hashes it
    immediately, so the new account is usable right away but the invited
    person has no way to learn that password out of band. A proper flow
    (emailed invite link + "set your password" page) is a future
    enhancement; not building it now to avoid over-engineering the MVP.
    """
    _assert_same_agency(invited_by, agency_id)

    if db.query(User).filter(User.email == data.email).first() is not None:
        raise ConflictError("An account with this email already exists")

    temporary_password = secrets.token_urlsafe(16)
    staff = User(
        email=data.email,
        full_name=data.full_name,
        role=data.role,
        agency_id=agency_id,
        hashed_password=hash_password(temporary_password),
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)
    logger.info(
        "Invited staff user_id=%s email=%s role=%s into agency_id=%s (invited_by=%s)",
        staff.id,
        staff.email,
        staff.role,
        agency_id,
        invited_by.id,
    )
    return staff


def update_staff_role(db: Session, agency_id: int, user_id: int, new_role: UserRole, acting_user: User) -> User:
    """Update a staff member's role. `new_role` is restricted to
    agency_admin/agency_agent at the schema layer (StaffRoleUpdateRequest),
    so this can never escalate someone to agency_owner/platform_admin."""
    _assert_same_agency(acting_user, agency_id)

    staff = db.query(User).filter(User.id == user_id, User.agency_id == agency_id).first()
    if staff is None:
        raise NotFoundError("Staff member")

    staff.role = new_role
    db.commit()
    db.refresh(staff)
    return staff


def remove_staff(db: Session, agency_id: int, user_id: int, acting_user: User) -> None:
    """Soft-remove a staff member: deactivate the account and revoke all of
    their outstanding refresh tokens."""
    _assert_same_agency(acting_user, agency_id)

    staff = db.query(User).filter(User.id == user_id, User.agency_id == agency_id).first()
    if staff is None:
        raise NotFoundError("Staff member")

    staff.is_active = False

    db.query(RefreshToken).filter(
        RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
    ).update({"revoked_at": datetime.now(timezone.utc)}, synchronize_session=False)

    db.commit()
