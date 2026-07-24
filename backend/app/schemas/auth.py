"""Pydantic schemas for the auth module."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field

from app.models.user import UserRole


class RegisterRequest(BaseModel):
    """POST /auth/register — creates a new Agency + its owner User."""

    agency_name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str | None = None


class LoginRequest(BaseModel):
    """POST /auth/login — JSON email+password login for the SPA frontend."""

    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    """POST /auth/refresh and POST /auth/logout — body carrying a raw
    refresh token (the JWT string, not its DB-side hash)."""

    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str | None
    role: UserRole
    agency_id: int | None
    client_business_id: int | None
    is_active: bool
    is_verified: bool
    avatar_url: str | None

    class Config:
        from_attributes = True
