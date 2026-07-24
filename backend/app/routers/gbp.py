"""GBP (Google Business Profile) OAuth connection + location sync endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import assert_client_business_access, get_current_user, require_role
from app.auth.gbp_oauth import (
    build_gbp_oauth_state,
    exchange_gbp_code,
    get_gbp_authorization_url,
    parse_gbp_oauth_state,
)
from app.config import settings
from app.database import get_db
from app.exceptions import AppException, NotFoundError
from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation
from app.models.user import User, UserRole
from app.schemas.gbp import GbpLocationResponse, GbpLocationUpdateRequest, GbpOAuthConnectResponse
from app.services import gbp_oauth_service, gbp_sync

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/gbp", tags=["gbp"])

_AGENCY_ROLES = (UserRole.agency_owner, UserRole.agency_admin, UserRole.agency_agent)


def _get_client_business_or_404(db: Session, client_business_id: int) -> ClientBusiness:
    client_business = (
        db.query(ClientBusiness).filter(ClientBusiness.id == client_business_id).first()
    )
    if client_business is None:
        raise NotFoundError("Client business")
    return client_business


def _get_location_or_404(db: Session, location_id: int) -> GbpLocation:
    location = db.query(GbpLocation).filter(GbpLocation.id == location_id).first()
    if location is None:
        raise NotFoundError("GBP location")
    return location


def _assert_access_to_location(db: Session, user: User, location: GbpLocation) -> ClientBusiness:
    client_business = _get_client_business_or_404(db, location.client_business_id)
    assert_client_business_access(user, client_business)
    return client_business


# ---------------------------------------------------------------------------
# Locations
# ---------------------------------------------------------------------------
@router.get("/locations", response_model=list[GbpLocationResponse])
async def list_locations(
    client_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[GbpLocation]:
    client_business = _get_client_business_or_404(db, client_id)
    assert_client_business_access(user, client_business)
    return (
        db.query(GbpLocation)
        .filter(GbpLocation.client_business_id == client_id)
        .order_by(GbpLocation.id)
        .all()
    )


@router.get("/locations/{location_id}", response_model=GbpLocationResponse)
async def get_location(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GbpLocation:
    location = _get_location_or_404(db, location_id)
    _assert_access_to_location(db, user, location)
    return location


@router.put("/locations/{location_id}", response_model=GbpLocationResponse)
async def update_location(
    location_id: int,
    data: GbpLocationUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*_AGENCY_ROLES)),
) -> GbpLocation:
    location = _get_location_or_404(db, location_id)
    _assert_access_to_location(db, user, location)

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(location, field, value)

    db.commit()
    db.refresh(location)
    return location


@router.post("/locations/{location_id}/sync", response_model=GbpLocationResponse)
async def sync_location(
    location_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*_AGENCY_ROLES)),
) -> GbpLocation:
    location = _get_location_or_404(db, location_id)
    _assert_access_to_location(db, user, location)
    return await gbp_sync.sync_location(db, location)


# ---------------------------------------------------------------------------
# OAuth connect / callback / revoke
# ---------------------------------------------------------------------------
@router.get("/oauth/connect", response_model=GbpOAuthConnectResponse)
async def oauth_connect(
    client_business_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> GbpOAuthConnectResponse:
    client_business = _get_client_business_or_404(db, client_business_id)
    assert_client_business_access(user, client_business)

    state = build_gbp_oauth_state(client_business_id)
    return GbpOAuthConnectResponse(authorization_url=get_gbp_authorization_url(state))


@router.get("/oauth/callback")
async def oauth_callback(code: str, state: str, db: Session = Depends(get_db)) -> RedirectResponse:
    """PUBLIC endpoint — Google redirects the user's browser here directly
    after consent, so there is no Bearer token available on this request.
    Tenant scoping instead comes from `client_business_id`, recovered from
    the `state` param that was embedded when the flow was initiated (see
    app.auth.gbp_oauth for the CSRF/state caveat).

    MVP LIMITATION: this always records the resulting token grant as
    `granted_via="client_oauth"`. Distinguishing an agency-manager-initiated
    invite flow (`granted_via="agency_manager_invite"`) would require
    threading extra context (who initiated the invite, and for what
    purpose) through the OAuth `state` param and the frontend flow that
    kicks it off — that UI/flow isn't built in this pass, so every
    connection through this callback is attributed to the client OAuth
    path for now.
    """
    try:
        client_business_id = parse_gbp_oauth_state(state)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    client_business = _get_client_business_or_404(db, client_business_id)

    try:
        token_data = await exchange_gbp_code(code)
        token = gbp_oauth_service.store_tokens(
            db,
            client_business_id=client_business.id,
            connected_by_user_id=None,
            token_data=token_data,
            granted_via="client_oauth",
        )
        access_token = gbp_oauth_service.decrypt_token(token.access_token_encrypted)
        await gbp_sync.discover_and_link_locations(db, client_business.id, access_token)
    except AppException:
        raise
    except Exception as exc:
        logger.error(
            "GBP OAuth callback failed for client_business_id=%s: %s",
            client_business_id,
            exc,
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Google Business Profile connection failed"
        ) from exc

    redirect_url = f"{settings.FRONTEND_URL}/clients/{client_business_id}/gbp?connected=true"
    return RedirectResponse(url=redirect_url)


@router.delete("/oauth/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_oauth_token(
    token_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_role(*_AGENCY_ROLES)),
) -> None:
    gbp_oauth_service.revoke_token(db, token_id, user)
