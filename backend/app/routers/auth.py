"""Auth endpoints: registration, login, token refresh/logout, current user,
and Google OAuth login."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.google import exchange_google_code, get_google_authorization_url
from app.auth.jwt import create_access_token
from app.config import settings
from app.database import get_db
from app.exceptions import AppException
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_token_pair(db: Session, user: User) -> TokenResponse:
    access_token = create_access_token(user.id)
    refresh_token = auth_service.create_refresh_token_record(db, user.id)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Create a new Agency + its owner User, then auto-login (issue tokens)."""
    user = auth_service.register_agency(db, data)
    logger.info("New agency registered: user_id=%s", user.id)
    return _issue_token_pair(db, user)


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """JSON email+password login. (skills/BACKEND.md's example uses
    OAuth2PasswordRequestForm purely so Swagger's "Authorize" button works;
    since this API is consumed by a React SPA rather than the Swagger UI, a
    JSON body is the more practical choice here — the `LoginRequest`
    schema mirrors `RegisterRequest`.)
    """
    user = auth_service.authenticate_user(db, data.email, data.password)
    return _issue_token_pair(db, user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Rotate a refresh token: validates it, revokes it, and issues a new pair."""
    access_token, refresh_token = auth_service.rotate_refresh_token(db, data.refresh_token)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest, db: Session = Depends(get_db)) -> None:
    """Revoke the given refresh token. Idempotent; always 204."""
    auth_service.revoke_refresh_token(db, data.refresh_token)


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/google/login")
async def google_login() -> dict[str, str]:
    """Returns the Google authorization URL for the frontend to redirect to."""
    return {"authorization_url": get_google_authorization_url()}


@router.get("/google/callback")
async def google_callback(code: str, db: Session = Depends(get_db)) -> RedirectResponse:
    """Exchanges the Google auth code, logs the user in, and redirects to the
    frontend with tokens in the query string.

    MVP choice: redirect-with-tokens-in-query rather than returning JSON
    directly. This endpoint is reached via a full-page browser navigation
    from Google's consent screen (not a fetch/XHR call the frontend
    controls), so a JSON response body isn't readable by the SPA — a
    redirect is the only way to hand tokens back to it. The frontend's
    `/auth/callback` route is expected to read `access_token` /
    `refresh_token` from the query string, persist them, then strip them
    from the URL (history.replaceState) so tokens don't linger in browser
    history.
    """
    try:
        profile = await exchange_google_code(code)
        user = auth_service.get_or_create_user_from_google(db, profile)
    except AppException:
        raise
    except Exception as exc:
        logger.error("Google OAuth callback failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Google authentication failed"
        ) from exc

    tokens = _issue_token_pair(db, user)
    redirect_url = (
        f"{settings.FRONTEND_URL}/auth/callback"
        f"?access_token={tokens.access_token}&refresh_token={tokens.refresh_token}"
    )
    return RedirectResponse(url=redirect_url)
