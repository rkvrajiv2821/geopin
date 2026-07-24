"""Business logic for registration, authentication, and refresh-token
lifecycle management."""

import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone

from jose import JWTError
from sqlalchemy.orm import Session

from app.auth.jwt import (
    create_access_token,
    create_refresh_token,
    hash_password,
    verify_password,
)
from app.auth.jwt import decode_token as decode_jwt
from app.config import settings
from app.exceptions import AppException, ConflictError
from app.models.agency import Agency
from app.models.refresh_token import RefreshToken
from app.models.user import User, UserRole
from app.schemas.auth import RegisterRequest

logger = logging.getLogger(__name__)


class InvalidCredentialsError(AppException):
    """401 — bad email/password, or an invalid/expired/revoked refresh token."""

    def __init__(self, message: str = "Invalid email or password"):
        super().__init__(message, "INVALID_CREDENTIALS", 401)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "agency"


def _unique_agency_slug(db: Session, base_slug: str) -> str:
    slug = base_slug
    suffix = 1
    while db.query(Agency).filter(Agency.slug == slug).first() is not None:
        suffix += 1
        slug = f"{base_slug}-{suffix}"
    return slug


def register_agency(db: Session, data: RegisterRequest) -> User:
    """Create a new Agency and its owner User in a single DB transaction.

    Raises `ConflictError` if a user with `data.email` already exists.
    """
    if db.query(User).filter(User.email == data.email).first() is not None:
        raise ConflictError("An account with this email already exists")

    try:
        agency = Agency(
            name=data.agency_name,
            slug=_unique_agency_slug(db, _slugify(data.agency_name)),
        )
        db.add(agency)
        db.flush()  # assign agency.id without committing

        user = User(
            email=data.email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
            role=UserRole.agency_owner,
            agency_id=agency.id,
            is_active=True,
        )
        db.add(user)
        db.flush()  # assign user.id

        agency.owner_user_id = user.id

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(user)
    logger.info("Registered agency %s (id=%s) with owner user_id=%s", agency.slug, agency.id, user.id)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Validate email/password credentials and return the matching User.

    Raises `InvalidCredentialsError` (401) on any failure — deliberately
    does not distinguish "no such user" from "wrong password" in the
    response to avoid leaking account existence.
    """
    user = db.query(User).filter(User.email == email).first()
    if user is None or user.hashed_password is None:
        raise InvalidCredentialsError()
    if not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InvalidCredentialsError("This account has been deactivated")
    return user


def _hash_token(raw_token: str) -> str:
    """Never store raw refresh tokens — only their SHA-256 hash."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_refresh_token_record(db: Session, user_id: int) -> str:
    """Issue a new refresh JWT for `user_id` and persist only its hash.

    Returns the raw (unhashed) refresh token — this is the only place it
    exists in plaintext, and it must be handed back to the caller
    immediately (it cannot be recovered from the DB afterward).
    """
    raw_token = create_refresh_token(user_id)
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    record = RefreshToken(
        user_id=user_id,
        token_hash=_hash_token(raw_token),
        expires_at=expires_at,
    )
    db.add(record)
    db.commit()
    return raw_token


def revoke_refresh_token(db: Session, raw_token: str) -> None:
    """Mark a refresh token as revoked (idempotent — no-op if not found or
    already revoked)."""
    token_hash = _hash_token(raw_token)
    record = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == token_hash, RefreshToken.revoked_at.is_(None))
        .first()
    )
    if record is not None:
        record.revoked_at = datetime.now(timezone.utc)
        db.commit()


def rotate_refresh_token(db: Session, raw_token: str) -> tuple[str, str]:
    """Validate `raw_token`, revoke it, and issue a fresh access/refresh pair.

    Raises `InvalidCredentialsError` if the token is malformed, expired,
    already revoked, or unknown to the DB.
    """
    try:
        payload = decode_jwt(raw_token)
    except JWTError as exc:
        raise InvalidCredentialsError("Invalid or expired refresh token") from exc

    if payload.get("type") != "refresh":
        raise InvalidCredentialsError("Invalid or expired refresh token")

    token_hash = _hash_token(raw_token)
    record = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()

    if record is None or record.revoked_at is not None:
        raise InvalidCredentialsError("Invalid or expired refresh token")

    now = datetime.now(timezone.utc)
    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise InvalidCredentialsError("Invalid or expired refresh token")

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidCredentialsError("Invalid or expired refresh token") from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise InvalidCredentialsError("Invalid or expired refresh token")

    # Revoke the old token before issuing a new pair (single-use refresh tokens).
    record.revoked_at = now
    db.commit()

    new_access = create_access_token(user_id)
    new_refresh = create_refresh_token_record(db, user_id)
    return new_access, new_refresh


def get_or_create_user_from_google(db: Session, google_profile: dict) -> User:
    """Log a user in via Google — LOGIN OAuth only (not the GBP-scoped OAuth
    used elsewhere to connect a client's Google Business Profile account).

    LIMITATION (MVP): this only logs in *existing* users, matched by
    `google_id` first and falling back to `email`. A brand-new Google
    sign-in has no agency to attach to, so we deliberately do not
    auto-create an agency/user here — that would either orphan the user
    (no agency_id) or require guessing tenant context. If "sign up with
    Google" is needed later, thread agency context through the OAuth
    `state` param on the initiating request and branch on it here.
    """
    google_id = google_profile.get("google_id")
    email = google_profile.get("email")

    user = None
    if google_id:
        user = db.query(User).filter(User.google_id == google_id).first()
    if user is None and email:
        user = db.query(User).filter(User.email == email).first()

    if user is None:
        raise ConflictError("No account found for this Google account — please register first")

    if not user.is_active:
        raise InvalidCredentialsError("This account has been deactivated")

    changed = False
    if google_id and user.google_id != google_id:
        user.google_id = google_id
        changed = True
    if not user.avatar_url and google_profile.get("avatar_url"):
        user.avatar_url = google_profile["avatar_url"]
        changed = True

    if changed:
        db.commit()
        db.refresh(user)

    return user
