"""Token encryption + lifecycle management for the GBP OAuth connection.

Encryption: access/refresh tokens are encrypted at rest with Fernet
(symmetric, authenticated encryption) using `settings.TOKEN_ENCRYPTION_KEY`.

    TOKEN_ENCRYPTION_KEY must be a valid Fernet key: 32 url-safe
    base64-encoded bytes, e.g. generated once via:

        python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

    and stored as an env var — never hardcoded, never committed.

Decrypted plaintext tokens are NEVER logged. Only ids/status/expiry are
logged via the `logging` module (never `print`).
"""

import logging
from datetime import datetime, timedelta, timezone

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.auth.gbp_oauth import GBP_TOKEN_URL
from app.config import settings
from app.exceptions import AppException, NotFoundError
from app.models.client_business import ClientBusiness
from app.models.gbp_oauth_token import GbpOAuthToken
from app.models.user import User

logger = logging.getLogger(__name__)

# Refresh proactively if the access token expires within this window.
_REFRESH_SKEW = timedelta(minutes=5)


class TokenEncryptionError(AppException):
    """Raised when TOKEN_ENCRYPTION_KEY is missing/invalid, or a stored
    token fails to decrypt (e.g. the key was rotated)."""

    def __init__(self, message: str = "GBP token encryption is misconfigured"):
        super().__init__(message, "TOKEN_ENCRYPTION_ERROR", 500)


class GbpTokenExpiredError(AppException):
    """Raised when there is no usable (active, refreshable) GBP token for a
    client business."""

    def __init__(self, message: str = "No valid Google Business Profile connection"):
        super().__init__(message, "GBP_TOKEN_UNAVAILABLE", 409)


def _get_fernet() -> Fernet:
    key = settings.TOKEN_ENCRYPTION_KEY
    if not key:
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY is not configured")
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        # Fernet() raises ValueError for a malformed key (wrong length /
        # not valid urlsafe base64).
        logger.error("TOKEN_ENCRYPTION_KEY is not a valid Fernet key")
        raise TokenEncryptionError("TOKEN_ENCRYPTION_KEY is not a valid Fernet key") from exc


def encrypt_token(raw: str) -> str:
    """Encrypt a plaintext OAuth token for storage."""
    fernet = _get_fernet()
    return fernet.encrypt(raw.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted: str) -> str:
    """Decrypt a stored OAuth token. Raises `TokenEncryptionError` if the
    ciphertext is invalid/tampered or was encrypted under a different key."""
    fernet = _get_fernet()
    try:
        return fernet.decrypt(encrypted.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        logger.error("Failed to decrypt a stored GBP token (invalid token/key mismatch)")
        raise TokenEncryptionError("Stored GBP token could not be decrypted") from exc


def store_tokens(
    db: Session,
    client_business_id: int,
    connected_by_user_id: int | None,
    token_data: dict,
    granted_via: str,
) -> GbpOAuthToken:
    """Persist a new GBP OAuth token grant, encrypting both tokens.

    `token_data` is Google's raw token-endpoint response, expected to
    contain `access_token`, `refresh_token`, `expires_in`, and `scope`.
    Deactivates any previously active token for this client business first,
    so `get_valid_access_token` never has to disambiguate between multiple
    active grants.
    """
    access_token = token_data.get("access_token")
    refresh_token = token_data.get("refresh_token")
    if not access_token or not refresh_token:
        raise AppException(
            "Google did not return both an access_token and refresh_token "
            "(refresh_token is only issued with access_type=offline + prompt=consent)",
            "GBP_OAUTH_TOKEN_MISSING",
            400,
        )

    expires_in = token_data.get("expires_in", 3600)
    token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    db.query(GbpOAuthToken).filter(
        GbpOAuthToken.client_business_id == client_business_id,
        GbpOAuthToken.is_active.is_(True),
    ).update({"is_active": False}, synchronize_session=False)

    token = GbpOAuthToken(
        client_business_id=client_business_id,
        connected_by_user_id=connected_by_user_id,
        provider="google",
        access_token_encrypted=encrypt_token(access_token),
        refresh_token_encrypted=encrypt_token(refresh_token),
        token_expiry=token_expiry,
        scopes=token_data.get("scope", ""),
        granted_via=granted_via,
        is_active=True,
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    logger.info(
        "Stored GBP OAuth token id=%s for client_business_id=%s (granted_via=%s)",
        token.id,
        client_business_id,
        granted_via,
    )
    return token


async def _refresh_access_token(refresh_token: str) -> dict:
    """Exchange a refresh_token for a new access_token via Google's OAuth
    refresh grant. Raises `httpx.HTTPStatusError` if Google rejects it."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            GBP_TOKEN_URL,
            data={
                "client_id": settings.GBP_OAUTH_CLIENT_ID,
                "client_secret": settings.GBP_OAUTH_CLIENT_SECRET,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        response.raise_for_status()
        return response.json()


def _get_active_token(db: Session, client_business_id: int) -> GbpOAuthToken:
    token = (
        db.query(GbpOAuthToken)
        .filter(
            GbpOAuthToken.client_business_id == client_business_id,
            GbpOAuthToken.is_active.is_(True),
        )
        .order_by(GbpOAuthToken.created_at.desc())
        .first()
    )
    if token is None:
        raise GbpTokenExpiredError(
            "This client business has no active Google Business Profile connection"
        )
    return token


async def get_valid_access_token(db: Session, client_business_id: int) -> str:
    """Return a currently-valid plaintext access token for `client_business_id`,
    refreshing it first if it's within 5 minutes of expiry (or already
    expired).

    NEVER logs the decrypted token value.
    """
    token = _get_active_token(db, client_business_id)

    now = datetime.now(timezone.utc)
    token_expiry = token.token_expiry
    if token_expiry is not None and token_expiry.tzinfo is None:
        token_expiry = token_expiry.replace(tzinfo=timezone.utc)

    needs_refresh = token_expiry is None or token_expiry <= now + _REFRESH_SKEW
    if not needs_refresh:
        return decrypt_token(token.access_token_encrypted)

    refresh_token = decrypt_token(token.refresh_token_encrypted)
    try:
        refreshed = await _refresh_access_token(refresh_token)
    except httpx.HTTPStatusError as exc:
        logger.error(
            "Failed to refresh GBP access token for client_business_id=%s: HTTP %s",
            client_business_id,
            exc.response.status_code,
        )
        raise GbpTokenExpiredError(
            "Google rejected the stored GBP refresh token; the client must reconnect"
        ) from exc

    new_access_token = refreshed.get("access_token")
    if not new_access_token:
        logger.error(
            "GBP token refresh response missing access_token for client_business_id=%s",
            client_business_id,
        )
        raise GbpTokenExpiredError("Google did not return a refreshed access token")

    expires_in = refreshed.get("expires_in", 3600)
    token.access_token_encrypted = encrypt_token(new_access_token)
    token.token_expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    # Google does not always return a new refresh_token on refresh; only
    # overwrite ours if one was actually returned.
    new_refresh_token = refreshed.get("refresh_token")
    if new_refresh_token:
        token.refresh_token_encrypted = encrypt_token(new_refresh_token)

    db.commit()
    logger.info(
        "Refreshed GBP access token id=%s for client_business_id=%s", token.id, client_business_id
    )
    return new_access_token


def revoke_token(db: Session, token_id: int, current_user: User) -> None:
    """Deactivate a stored GBP OAuth token. Enforces tenant access via the
    token's owning client_business before mutating anything."""
    # Imported here (rather than at module scope) to avoid a circular
    # import: app.auth.dependencies imports app.models, and this module is
    # imported by routers that also import app.auth.dependencies.
    from app.auth.dependencies import assert_client_business_access

    token = db.query(GbpOAuthToken).filter(GbpOAuthToken.id == token_id).first()
    if token is None:
        raise NotFoundError("GBP OAuth token")

    client_business = (
        db.query(ClientBusiness).filter(ClientBusiness.id == token.client_business_id).first()
    )
    if client_business is None:
        raise NotFoundError("Client business")

    assert_client_business_access(current_user, client_business)

    token.is_active = False
    db.commit()
    logger.info("Revoked GBP OAuth token id=%s by user_id=%s", token_id, current_user.id)


__all__ = [
    "GbpTokenExpiredError",
    "TokenEncryptionError",
    "encrypt_token",
    "decrypt_token",
    "store_tokens",
    "get_valid_access_token",
    "revoke_token",
]
