"""Pydantic schemas for the agency + staff-management module."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.user import UserRole

# Roles that may be assigned to a staff member via the invite/role-update
# endpoints. Deliberately excludes agency_owner and platform_admin so this
# module can never be used to escalate someone to those roles.
_INVITABLE_STAFF_ROLES = {UserRole.agency_admin, UserRole.agency_agent}


class AgencyResponse(BaseModel):
    id: int
    name: str
    slug: str
    plan: str
    logo_url: str | None
    website: str | None
    phone: str | None
    is_active: bool

    class Config:
        from_attributes = True


class AgencyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    logo_url: str | None = None
    website: str | None = None
    phone: str | None = None


class StaffInviteRequest(BaseModel):
    """POST /agencies/{id}/users/invite — role must be agency_admin or
    agency_agent; inviting as agency_owner/platform_admin is never allowed
    through this endpoint."""

    email: EmailStr
    full_name: str | None = None
    role: UserRole

    @field_validator("role")
    @classmethod
    def _validate_invitable_role(cls, value: UserRole) -> UserRole:
        if value not in _INVITABLE_STAFF_ROLES:
            raise ValueError("role must be one of: agency_admin, agency_agent")
        return value


class StaffResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str | None
    role: UserRole
    is_active: bool

    class Config:
        from_attributes = True


class StaffRoleUpdateRequest(BaseModel):
    role: UserRole

    @field_validator("role")
    @classmethod
    def _validate_invitable_role(cls, value: UserRole) -> UserRole:
        if value not in _INVITABLE_STAFF_ROLES:
            raise ValueError("role must be one of: agency_admin, agency_agent")
        return value
