"""Business logic for the notifications module.

`create_notification` is the ONLY function other services/modules should
ever use to write to the `notifications` table (e.g. to raise a
review-needs-reply, audit-completed, or gbp-sync-error notification). Do
not construct/commit `Notification` rows directly elsewhere — route all
writes through this helper so notification creation stays centralized and
consistent.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.exceptions import NotFoundError
from app.models.notification import Notification, NotificationType
from app.models.user import User

logger = logging.getLogger(__name__)


def list_notifications(db: Session, current_user: User) -> list[Notification]:
    return (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )


def mark_read(db: Session, current_user: User, notification_id: int) -> Notification:
    notification = (
        db.query(Notification).filter(Notification.id == notification_id).first()
    )
    if notification is None or notification.user_id != current_user.id:
        # Raise a generic NotFoundError (not a 403/TenantMismatchError) so we
        # don't leak the existence of other users' notifications.
        raise NotFoundError("Notification")

    notification.is_read = True
    notification.read_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(notification)
    return notification


def mark_all_read(db: Session, current_user: User) -> int:
    now = datetime.now(timezone.utc)
    count = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read.is_(False))
        .update({"is_read": True, "read_at": now}, synchronize_session=False)
    )
    db.commit()
    return count


def create_notification(
    db: Session,
    *,
    user_id: int,
    agency_id: int | None,
    type: NotificationType,
    title: str,
    message: str,
    link_url: str | None = None,
) -> Notification:
    """Reusable helper for other modules to raise a notification.

    This is the only sanctioned way to write to the `notifications` table —
    see module docstring.
    """
    notification = Notification(
        user_id=user_id,
        agency_id=agency_id,
        type=type,
        title=title,
        message=message,
        link_url=link_url,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    logger.info(
        "Created notification id=%s user_id=%s type=%s", notification.id, user_id, type
    )
    return notification
