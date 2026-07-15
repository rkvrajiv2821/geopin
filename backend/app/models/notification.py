import enum

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text

from app.database import Base
from app.models.base import TimestampMixin


class NotificationType(str, enum.Enum):
    review_needs_reply = "review_needs_reply"
    audit_completed = "audit_completed"
    onboarding_invite_accepted = "onboarding_invite_accepted"
    gbp_sync_error = "gbp_sync_error"
    ai_content_ready_for_approval = "ai_content_ready_for_approval"


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agency_id = Column(Integer, ForeignKey("agencies.id"), nullable=True, index=True)

    type = Column(Enum(NotificationType), nullable=False)
    title = Column(String(255))
    message = Column(Text)
    link_url = Column(String(500), nullable=True)

    is_read = Column(Boolean, default=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
