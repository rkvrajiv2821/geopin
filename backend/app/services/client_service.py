"""Business logic for client-business management.

Every function that fetches a `ClientBusiness` by id calls
`assert_client_business_access` before returning/mutating it, so tenant
isolation is enforced centrally rather than re-implemented per endpoint.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.auth.dependencies import assert_client_business_access
from app.exceptions import AppException, NotFoundError, TenantMismatchError
from app.models.client_business import ClientBusiness, ClientBusinessStatus
from app.models.user import User, UserRole
from app.schemas.client_business import ClientBusinessCreateRequest, ClientBusinessUpdateRequest

logger = logging.getLogger(__name__)

_AGENCY_ROLES = {UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent}
_CLIENT_MUTATION_ROLES = {UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent}


class ForbiddenError(AppException):
    """403 — authenticated, but not permitted to perform this action."""

    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(message, "FORBIDDEN", 403)


def list_clients(db: Session, current_user: User) -> list[ClientBusiness]:
    query = db.query(ClientBusiness).filter(ClientBusiness.is_deleted.is_(False))

    if current_user.role in _AGENCY_ROLES:
        return query.filter(ClientBusiness.agency_id == current_user.agency_id).all()

    if current_user.role == UserRole.client_owner:
        return query.filter(ClientBusiness.id == current_user.client_business_id).all()

    # platform_admin or any other role with no client scope: nothing to list.
    return []


def create_client(db: Session, current_user: User, data: ClientBusinessCreateRequest) -> ClientBusiness:
    """Only agency roles may create a client business. Route-level
    `require_role` already restricts this endpoint to agency_owner/
    agency_admin/agency_agent — this is a defense-in-depth check that the
    acting user actually has a tenant to attach the new client to."""
    if current_user.agency_id is None:
        raise TenantMismatchError("This account is not associated with an agency")

    client = ClientBusiness(
        agency_id=current_user.agency_id,
        created_by_user_id=current_user.id,
        status=ClientBusinessStatus.onboarding,
        **data.model_dump(),
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    logger.info(
        "Created client_business id=%s for agency_id=%s (created_by=%s)",
        client.id,
        client.agency_id,
        current_user.id,
    )
    return client


def get_client(db: Session, current_user: User, client_id: int) -> ClientBusiness:
    client = (
        db.query(ClientBusiness)
        .filter(ClientBusiness.id == client_id, ClientBusiness.is_deleted.is_(False))
        .first()
    )
    if client is None:
        raise NotFoundError("Client business")

    assert_client_business_access(current_user, client)
    return client


def update_client(
    db: Session, current_user: User, client_id: int, data: ClientBusinessUpdateRequest
) -> ClientBusiness:
    client = get_client(db, current_user, client_id)

    if current_user.role not in _CLIENT_MUTATION_ROLES:
        raise ForbiddenError("Only agency staff may update this client business")

    update_fields = data.model_dump(exclude_unset=True)
    for field, value in update_fields.items():
        setattr(client, field, value)

    db.commit()
    db.refresh(client)
    return client


def soft_delete_client(db: Session, current_user: User, client_id: int) -> None:
    """agency_owner/agency_admin only (also enforced at the route level via
    `require_role`)."""
    client = get_client(db, current_user, client_id)

    if current_user.role not in {UserRole.agency_owner, UserRole.agency_admin}:
        raise ForbiddenError("Only an agency owner or admin may delete this client business")

    client.is_deleted = True
    client.deleted_at = datetime.now(timezone.utc)
    db.commit()
