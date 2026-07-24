"""Onboarding endpoints: agency-side invite management plus the public
invite-validation/accept flow used by the client-facing accept-invite page."""

import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_agency_user
from app.auth.jwt import create_access_token
from app.database import get_db
from app.exceptions import ConflictError, NotFoundError
from app.models.client_business import ClientBusiness
from app.models.onboarding_invite import OnboardingInvite
from app.models.user import User
from app.schemas.client_business import ClientBusinessResponse
from app.schemas.onboarding import (
    OnboardingAcceptRequest,
    OnboardingInviteCreateRequest,
    OnboardingInviteResponse,
    OnboardingInviteValidateResponse,
    OnboardingStartRequest,
    TokenResponse,
)
from app.services import auth_service, onboarding_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


@router.post(
    "/invites",
    response_model=OnboardingInviteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    client_business_id: int,
    data: OnboardingInviteCreateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_agency_user),
) -> OnboardingInviteResponse:
    """Create an onboarding invite for `client_business_id`. Agency roles only."""
    invite = onboarding_service.create_invite(db, user, client_business_id, data.email)
    return OnboardingInviteResponse.model_validate(invite)


@router.get("/invites", response_model=list[OnboardingInviteResponse])
async def list_invites(
    client_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_agency_user),
) -> list[OnboardingInviteResponse]:
    """List onboarding invites for a client business. Agency roles only."""
    invites = onboarding_service.list_invites(db, user, client_id)
    return [OnboardingInviteResponse.model_validate(invite) for invite in invites]


@router.get("/invites/{token}", response_model=OnboardingInviteValidateResponse)
async def validate_invite(token: str, db: Session = Depends(get_db)) -> OnboardingInviteValidateResponse:
    """PUBLIC — checks whether an invite token is still usable, for the
    accept-invite page to decide whether to render the accept form. Any
    "invalid" state (not found, expired, completed) is reported as
    `valid=False` rather than raising, so the frontend gets a single
    consistent shape to branch on."""
    try:
        invite, client = onboarding_service.validate_invite(db, token)
    except NotFoundError:
        return OnboardingInviteValidateResponse(
            valid=False, client_business_name=None, email=None, status="not_found"
        )
    except ConflictError:
        # Expired / already completed — look up status for display purposes
        # without raising to the client.
        invite = db.query(OnboardingInvite).filter(OnboardingInvite.token == token).first()
        if invite is None:
            return OnboardingInviteValidateResponse(
                valid=False, client_business_name=None, email=None, status="not_found"
            )
        return OnboardingInviteValidateResponse(
            valid=False,
            client_business_name=None,
            email=invite.email,
            status=invite.status.value,
        )

    return OnboardingInviteValidateResponse(
        valid=True,
        client_business_name=client.name,
        email=invite.email,
        status=invite.status.value,
    )


@router.post("/invites/{token}/accept", response_model=TokenResponse)
async def accept_invite(
    token: str, data: OnboardingAcceptRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    """PUBLIC — accepts an onboarding invite, creating the client_owner
    account, then logs them in (issues a token pair) the same way
    auth_service does for register/login."""
    user = onboarding_service.accept_invite(db, token, data)
    access_token = create_access_token(user.id)
    refresh_token = auth_service.create_refresh_token_record(db, user.id)
    logger.info("Onboarding invite accepted, auto-login for user_id=%s", user.id)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/{client_id}/start", response_model=ClientBusinessResponse)
async def start_onboarding(
    client_id: int,
    data: OnboardingStartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_agency_user),
) -> ClientBusiness:
    """Records the first step of the onboarding wizard for a client
    business. Agency roles only."""
    return onboarding_service.start_onboarding(db, user, client_id, data)
