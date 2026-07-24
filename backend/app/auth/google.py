"""Google OAuth for LOGIN only.

This is distinct from the GBP-scoped OAuth that a separate module builds to
connect a client's Google Business Profile account (see
settings.GBP_OAUTH_*). This module only ever authenticates a *user* signing
into GeoPin AI itself.

Flow:
  1. Browser hits `GET /api/v1/auth/google/login`, which returns/redirects
     to the URL built by `get_google_authorization_url()`.
  2. Google redirects back to our backend at
     `settings.GOOGLE_OAUTH_REDIRECT_URI` (`/api/v1/auth/google/callback`)
     with a `code` query param.
  3. The callback route calls `exchange_google_code(code)` to exchange the
     code for tokens and fetch the user's profile, then logs the user in.

A backend callback (rather than a frontend callback) is used deliberately so
the authorization code exchange — which requires `GOOGLE_CLIENT_SECRET` —
never happens in the browser.
"""

import logging
from urllib.parse import urlencode

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"


def get_google_authorization_url(state: str | None = None) -> str:
    """Build the URL to redirect a user to for Google login.

    `state` may optionally be used to carry short-lived context (e.g. a
    signed agency-invite token) through the OAuth round trip.
    """
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "prompt": "select_account",
    }
    if state:
        params["state"] = state
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def exchange_google_code(code: str) -> dict:
    """Exchange an authorization `code` for the caller's Google profile.

    Returns a dict shaped as:
        {"email": str, "google_id": str, "full_name": str | None, "avatar_url": str | None}

    Raises `httpx.HTTPStatusError` if Google rejects the code/token request,
    or `ValueError` if Google's token response is missing an access token.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        token_response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.GOOGLE_OAUTH_REDIRECT_URI,
            },
        )
        token_response.raise_for_status()
        token_data = token_response.json()

        access_token = token_data.get("access_token")
        if not access_token:
            logger.error("Google token exchange response had no access_token")
            raise ValueError("Google token exchange failed: no access_token returned")

        userinfo_response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        userinfo_response.raise_for_status()
        profile = userinfo_response.json()

    return {
        "email": profile.get("email"),
        "google_id": profile.get("id"),
        "full_name": profile.get("name"),
        "avatar_url": profile.get("picture"),
    }
