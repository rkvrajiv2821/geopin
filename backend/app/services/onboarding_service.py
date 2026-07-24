"""Business logic for the client-onboarding invite flow.

Flow: an agency user creates an invite for a client_business (email +
token, 7-day expiry) -> the invitee opens a public link containing the
token (validate_invite, flips pending -> opened) -> the invitee submits a
password/full_name (accept_invite, creates their client_owner User and
marks the invite completed) -> the wizard's first step
(start_onboarding) records a few initial hints on the client_business.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import assert_client_business_access
from app.auth.jwt import hash_password
from app.exceptions import ConflictError, NotFoundError
from app.models.client_business import ClientBusiness
from app.models.onboarding_invite import OnboardingInvite, OnboardingInviteStatus
from app.models.user import User, UserRole
from app.schemas.onboarding import OnboardingAcceptRequest, OnboardingStartRequest

logger = logging.getLogger(__name__)

_INVITE_EXPIRY_DAYS = 7


def _get_client_business(db: Session, client_business_id: int) -> ClientBusiness:
    client = (
        db.query(ClientBusiness)
        .filter(ClientBusiness.id == client_business_id, ClientBusiness.is_deleted.is_(False))
        .first()
    )
    if client is None:
        raise NotFoundError("Client business")
    return client


def create_invite(
    db: Session, current_user: User, client_business_id: int, email: str
) -> OnboardingInvite:
    """Create a pending onboarding invite for `email`, scoped to
    `client_business_id`. Only callers with access to that client business
    (agency staff of the owning agency) may create one."""
    client = _get_client_business(db, client_business_id)
    assert_client_business_access(current_user, client)

    now = datetime.now(timezone.utc)
    invite = OnboardingInvite(
        client_business_id=client.id,
        agency_id=client.agency_id,
        token=secrets.token_urlsafe(32),
        email=email,
        status=OnboardingInviteStatus.pending,
        expires_at=now + timedelta(days=_INVITE_EXPIRY_DAYS),
        created_by_user_id=current_user.id,
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    logger.info(
        "Created onboarding invite id=%s for client_business_id=%s (created_by=%s)",
        invite.id,
        client.id,
        current_user.id,
    )
    return invite


def list_invites(db: Session, current_user: User, client_business_id: int) -> list[OnboardingInvite]:
    client = _get_client_business(db, client_business_id)
    assert_client_business_access(current_user, client)

    return (
        db.query(OnboardingInvite)
        .filter(OnboardingInvite.client_business_id == client.id)
        .order_by(OnboardingInvite.created_at.desc())
        .all()
    )


def validate_invite(db: Session, token: str) -> tuple[OnboardingInvite, ClientBusiness]:
    """PUBLIC lookup by raw token — no auth, used by the accept-invite page
    to check whether it should render the accept form.

    Flips `pending` -> `opened` on first view. Raises `NotFoundError` if the
    token doesn't exist, and `ConflictError` if the invite is already
    completed or has expired (auto-flipping status to `expired` in the
    latter case).
    """
    invite = db.query(OnboardingInvite).filter(OnboardingInvite.token == token).first()
    if invite is None:
        raise NotFoundError("Onboarding invite")

    now = datetime.now(timezone.utc)
    expires_at = invite.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if invite.status == OnboardingInviteStatus.completed:
        raise ConflictError("This invite has already been used")

    if expires_at < now:
        if invite.status != OnboardingInviteStatus.expired:
            invite.status = OnboardingInviteStatus.expired
            db.commit()
        raise ConflictError("This invite has expired")

    if invite.status == OnboardingInviteStatus.pending:
        invite.status = OnboardingInviteStatus.opened
        db.commit()
        db.refresh(invite)

    client = _get_client_business(db, invite.client_business_id)
    return invite, client


def accept_invite(db: Session, token: str, data: OnboardingAcceptRequest) -> User:
    """Re-validates the invite, creates the client_owner User for the
    invited email, and marks the invite completed.

    Raises `ConflictError` if the invite is unusable (already completed,
    expired) or if a user with that email already exists.
    """
    invite, client = validate_invite(db, token)

    if db.query(User).filter(User.email == invite.email).first() is not None:
        raise ConflictError("An account with this email already exists")

    user = User(
        email=invite.email,
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
        role=UserRole.client_owner,
        agency_id=None,
        client_business_id=client.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)

    invite.status = OnboardingInviteStatus.completed
    invite.completed_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except IntegrityError:
        # Two concurrent accept requests for the same invite/email can both
        # pass the pre-check above; the DB's unique constraint on User.email
        # is the real guard, so translate the resulting IntegrityError into
        # the same clean 409 the pre-check would have raised, instead of
        # letting it surface as an unhandled 500.
        db.rollback()
        raise ConflictError("An account with this email already exists") from None
    db.refresh(user)
    logger.info(
        "Onboarding invite id=%s accepted -> created user_id=%s for client_business_id=%s",
        invite.id,
        user.id,
        client.id,
    )
    return user


def start_onboarding(
    db: Session, current_user: User, client_business_id: int, data: OnboardingStartRequest
) -> ClientBusiness:
    """First step of the onboarding wizard. Persists only what
    `ClientBusiness` already has columns for (`name`, `industry_hint`);
    `description_hint` is accepted but not persisted yet — see
    `OnboardingStartRequest` docstring — full persistence lands with the
    AI onboarding module. Also bumps status off `onboarding` isn't done
    here since `onboarding` is the correct status until the wizard
    actually completes; this call just records the initial hints.
    """
    client = _get_client_business(db, client_business_id)
    assert_client_business_access(current_user, client)

    if data.name:
        client.name = data.name
    if data.category_hint:
        client.industry_hint = data.category_hint
    # data.description_hint: intentionally not persisted (no column yet).

    db.commit()
    db.refresh(client)
    logger.info(
        "start_onboarding recorded hints for client_business_id=%s (by user_id=%s)",
        client.id,
        current_user.id,
    )
    return client
