"""Auth dependencies shared across every router/service in the app.

These are the load-bearing exports other modules (agency/client, gbp,
onboarding) depend on:
    get_current_user
    get_current_agency_user
    get_current_client_user
    require_role(*roles)
    assert_client_business_access(user, client_business)
"""

import logging

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.auth.jwt import decode_token
from app.database import get_db
from app.exceptions import TenantMismatchError
from app.models.client_business import ClientBusiness
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

# tokenUrl is used only for OpenAPI docs metadata (the "Authorize" button);
# actual token validation happens entirely in get_current_user below.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

_AGENCY_ROLES = {UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent}


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> User:
    """Resolve the authenticated user from a bearer access token.

    The user row is always re-fetched from the DB by id — role/tenant
    fields are never trusted from the token payload itself — so that a role
    or tenant change (e.g. an admin demoting a user) takes effect
    immediately rather than waiting for the old access token to expire.
    """
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token)
    except JWTError as exc:
        logger.info("Rejected request with invalid/expired access token: %s", exc)
        raise credentials_error from exc

    if payload.get("type") != "access":
        raise credentials_error

    raw_sub = payload.get("sub")
    if raw_sub is None:
        raise credentials_error

    try:
        user_id = int(raw_sub)
    except (TypeError, ValueError):
        raise credentials_error from None

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise credentials_error

    return user


async def get_current_agency_user(user: User = Depends(get_current_user)) -> User:
    """Require the authenticated user to belong to an agency (tenant)."""
    if user.agency_id is None:
        raise TenantMismatchError("This account is not associated with an agency")
    return user


async def get_current_client_user(user: User = Depends(get_current_user)) -> User:
    """Require the authenticated user to belong to a client business."""
    if user.client_business_id is None:
        raise TenantMismatchError("This account is not associated with a client business")
    return user


def require_role(*roles: UserRole):
    """Dependency factory for role-gated routes.

    Usage:
        @router.post(..., dependencies=[Depends(require_role(UserRole.agency_owner))])
        # or
        async def handler(user: User = Depends(require_role(UserRole.agency_owner, UserRole.agency_admin))):
            ...
    """

    async def _require_role(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return _require_role


def assert_client_business_access(user: User, client_business: ClientBusiness) -> None:
    """Plain helper (NOT a FastAPI dependency) — call directly from service
    functions to enforce tenant isolation on a specific `client_business`.

    Access is allowed when either:
      - `user` holds an agency role (owner/admin/agent) and
        `client_business.agency_id == user.agency_id`, OR
      - `user.role == UserRole.client_owner` and
        `client_business.id == user.client_business_id`.

    Raises `TenantMismatchError` (403) otherwise.
    """
    if user.role in _AGENCY_ROLES and client_business.agency_id == user.agency_id:
        return
    if user.role == UserRole.client_owner and client_business.id == user.client_business_id:
        return

    raise TenantMismatchError()
