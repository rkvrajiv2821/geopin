"""Business logic for reading `AiGenerationLog` audit rows.

Tenant scoping mirrors the pattern in `client_service.list_clients`:
platform_admin sees everything, agency roles are scoped to their own
agency, and results are always capped and ordered for predictable paging.
"""

import logging

from sqlalchemy.orm import Session

from app.exceptions import AppException
from app.models.ai_generation_log import AiFeature, AiGenerationLog
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

_MAX_ROWS = 200
_AGENCY_ADMIN_ROLES = {UserRole.agency_owner, UserRole.agency_admin}


class InvalidFeatureError(AppException):
    """400 — the `feature` query param is not a recognized AiFeature value."""

    def __init__(self, feature: str):
        valid = ", ".join(f.value for f in AiFeature)
        super().__init__(
            f"Unknown feature {feature!r}. Valid values: {valid}",
            "INVALID_FEATURE",
            400,
        )


def list_generation_logs(
    db: Session,
    current_user: User,
    client_id: int | None,
    feature: str | None,
) -> list[AiGenerationLog]:
    """List AI generation logs visible to `current_user`.

    - `platform_admin` sees logs across every agency.
    - `agency_owner`/`agency_admin` see only logs for their own agency.

    Both roles may further narrow by `client_id` and/or `feature`. Route-level
    `require_role` already restricts which roles can reach this function.
    """
    query = db.query(AiGenerationLog)

    if current_user.role == UserRole.platform_admin:
        pass
    elif current_user.role in _AGENCY_ADMIN_ROLES:
        query = query.filter(AiGenerationLog.agency_id == current_user.agency_id)
    else:
        # Defense in depth: route-level require_role already excludes any
        # other role from reaching this function.
        return []

    if client_id is not None:
        query = query.filter(AiGenerationLog.client_business_id == client_id)

    if feature is not None:
        try:
            feature_enum = AiFeature(feature)
        except ValueError as exc:
            raise InvalidFeatureError(feature) from exc
        query = query.filter(AiGenerationLog.feature == feature_enum)

    return query.order_by(AiGenerationLog.created_at.desc()).limit(_MAX_ROWS).all()
