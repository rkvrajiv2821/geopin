import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import TimestampMixin


class OnboardingInviteStatus(str, enum.Enum):
    pending = "pending"
    opened = "opened"
    completed = "completed"
    expired = "expired"


class OnboardingInvite(Base, TimestampMixin):
    __tablename__ = "onboarding_invites"

    id = Column(Integer, primary_key=True, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agency_id = Column(Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(64), unique=True, index=True, nullable=False)
    email = Column(String(255), nullable=False)
    status = Column(Enum(OnboardingInviteStatus), default=OnboardingInviteStatus.pending, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    client_business = relationship("ClientBusiness")
    agency = relationship("Agency")
    created_by = relationship("User", foreign_keys=[created_by_user_id])
