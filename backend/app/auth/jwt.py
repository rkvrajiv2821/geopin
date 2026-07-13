"""Password hashing + JWT issuing/decoding utilities.

Conventions (see skills/BACKEND.md):
- Passwords are hashed with bcrypt via passlib's CryptContext.
- Access/refresh tokens are signed JWTs (python-jose) carrying a `sub`
  claim (the user id, as a string) and a `type` claim distinguishing
  "access" from "refresh" tokens. Both are signed with settings.SECRET_KEY
  / settings.ALGORITHM.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Check a plaintext password against a bcrypt hash."""
    return pwd_context.verify(plain, hashed)


def _create_token(user_id: int, token_type: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        # A random per-token id. Without this, two tokens minted for the
        # same user/type within the same second (iat has 1s resolution)
        # would be byte-for-byte identical JWTs, which breaks refresh-token
        # rotation: `rotate_refresh_token` looks up a `RefreshToken` row by
        # `token_hash`, and a hash collision between an old (now-revoked)
        # row and the newly issued row makes the lookup non-deterministic —
        # it can resolve to the stale revoked row and reject a token that
        # was just legitimately issued.
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_access_token(user_id: int) -> str:
    """Issue a short-lived access token (`type`: "access") for `user_id`."""
    return _create_token(
        user_id, "access", timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )


def create_refresh_token(user_id: int) -> str:
    """Issue a long-lived refresh token (`type`: "refresh") for `user_id`."""
    return _create_token(
        user_id, "refresh", timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )


def decode_token(token: str) -> dict:
    """Decode and validate a JWT.

    Raises `jose.JWTError` (or a subclass, e.g. `ExpiredSignatureError`) if
    the token is malformed, has an invalid signature, or has expired.
    Callers (e.g. auth/dependencies.py) are responsible for translating that
    into an HTTP-level error.
    """
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as exc:
        logger.info("JWT decode failed: %s", exc)
        raise
