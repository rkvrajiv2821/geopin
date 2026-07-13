"""Pydantic schemas for the onboarding module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.onboarding_invite import OnboardingInviteStatus

# Re-exported so routers can `from app.schemas.onboarding import TokenResponse`
# without reaching into app.schemas.auth directly.
from app.schemas.auth import TokenResponse  # noqa: F401


class OnboardingInviteCreateRequest(BaseModel):
    """POST /onboarding/invites body — client_business_id is taken from the
    query/path, not this body, so this only carries the invitee's email."""

    email: EmailStr


class OnboardingInviteResponse(BaseModel):
    id: int
    client_business_id: int
    email: EmailStr
    status: OnboardingInviteStatus
    expires_at: datetime
    created_at: datetime
    completed_at: datetime | None

    class Config:
        from_attributes = True


class OnboardingInviteValidateResponse(BaseModel):
    """GET /onboarding/invites/{token} — PUBLIC. Deliberately does not leak
    the invite id, agency, or token itself; just enough for the accept-invite
    page to render (or show an error state)."""

    valid: bool
    client_business_name: str | None
    email: str | None
    status: str


class OnboardingAcceptRequest(BaseModel):
    """POST /onboarding/invites/{token}/accept body — creates the
    client_owner account for the invited email."""

    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=1, max_length=150)


class OnboardingStartRequest(BaseModel):
    """POST /onboarding/{client_id}/start body — the first step of the
    onboarding wizard. Kept minimal: the full AI-driven onboarding flow
    (auto-detecting category, generating descriptions, etc.) is a future
    module. This just captures the client's initial confirmation/hints so
    the wizard has something to show while that module is built.

    Persistence note (see onboarding_service.start_onboarding): `name` and
    `category_hint` map onto ClientBusiness.name / ClientBusiness.industry_hint
    since those columns already exist. `description_hint` has no matching
    column on ClientBusiness yet, so it is accepted/validated here but not
    persisted — it will be stored once the AI onboarding module adds a place
    for it.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    category_hint: str | None = Field(default=None, max_length=100)
    description_hint: str | None = Field(default=None, max_length=2000)
