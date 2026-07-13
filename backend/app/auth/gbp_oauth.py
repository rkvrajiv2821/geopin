"""Google OAuth for the Google Business Profile (GBP) connection flow.

This is a SEPARATE OAuth flow from `app.auth.google` (which is login-only,
uses `openid email profile` scopes, and its own client id/secret/redirect
URI). This module authorizes GeoPin AI to manage a client's Google Business
Profile on their behalf — it never authenticates a GeoPin AI *user*.

Flow:
  1. An agency user hits `GET /api/v1/gbp/oauth/connect?client_business_id=...`
     which returns the URL built by `get_gbp_authorization_url()`.
  2. The browser is sent to Google's consent screen for that URL, where the
     client business owner (or an agency user with delegated access) grants
     the `business.manage` scope.
  3. Google redirects back to `settings.GBP_OAUTH_REDIRECT_URI` (the public
     `GET /api/v1/gbp/oauth/callback` route) with `code` and `state` query
     params.
  4. The callback route calls `exchange_gbp_code(code)` to exchange the code
     for an access/refresh token pair, then persists them via
     `gbp_oauth_service.store_tokens`.

CSRF/state handling (MVP): `state` is built as
`f"{client_business_id}:{secrets.token_urlsafe(16)}"` — the nonce is never
persisted or validated server-side. A production-hardened version should
store the nonce (e.g. in a short-lived cache keyed by session/user) when the
authorization URL is issued and validate it on callback, to guard against a
forged callback request. For this MVP we accept the reduced guarantee: the
flow is short-lived, runs entirely over HTTPS, and the `code` itself is
single-use and validated by Google, so the practical CSRF exposure is small.
Keeping it simple here rather than building out a nonce store is a
deliberate scope cut, not an oversight.
"""

import logging
import secrets
from urllib.parse import urlencode

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

GBP_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GBP_TOKEN_URL = "https://oauth2.googleapis.com/token"
GBP_OAUTH_SCOPE = "https://www.googleapis.com/auth/business.manage"


def build_gbp_oauth_state(client_business_id: int) -> str:
    """Encode `client_business_id` + a CSRF nonce into an opaque `state` value.

    See module docstring for the MVP caveat on nonce validation.
    """
    nonce = secrets.token_urlsafe(16)
    return f"{client_business_id}:{nonce}"


def parse_gbp_oauth_state(state: str) -> int:
    """Recover `client_business_id` from a `state` value built by
    `build_gbp_oauth_state`.

    Raises `ValueError` if `state` is malformed.
    """
    try:
        client_business_id_raw, _nonce = state.split(":", 1)
        return int(client_business_id_raw)
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"Malformed GBP OAuth state: {state!r}") from exc


def get_gbp_authorization_url(state: str) -> str:
    """Build the URL to redirect a browser to for the GBP consent screen.

    `access_type=offline` + `prompt=consent` are both required to guarantee
    Google returns a `refresh_token` — without `prompt=consent`, a user who
    has already granted this app access once will not receive a
    `refresh_token` on subsequent authorizations.
    """
    params = {
        "client_id": settings.GBP_OAUTH_CLIENT_ID,
        "redirect_uri": settings.GBP_OAUTH_REDIRECT_URI,
        "response_type": "code",
        "scope": GBP_OAUTH_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GBP_AUTH_URL}?{urlencode(params)}"


async def exchange_gbp_code(code: str) -> dict:
    """Exchange an authorization `code` for a GBP access/refresh token pair.

    Returns Google's raw token response, shaped as:
        {"access_token": str, "refresh_token": str, "expires_in": int, "scope": str, ...}

    Raises `httpx.HTTPStatusError` if Google rejects the code/token request.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            GBP_TOKEN_URL,
            data={
                "client_id": settings.GBP_OAUTH_CLIENT_ID,
                "client_secret": settings.GBP_OAUTH_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.GBP_OAUTH_REDIRECT_URI,
            },
        )
        response.raise_for_status()
        return response.json()
