import enum

from sqlalchemy import Column, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin


class ClientBusinessStatus(str, enum.Enum):
    onboarding = "onboarding"
    active = "active"
    paused = "paused"
    churned = "churned"


class ClientBusiness(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "client_businesses"

    id = Column(Integer, primary_key=True, index=True)
    agency_id = Column(Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    industry_hint = Column(String(100), nullable=True)
    website_url = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    address_line1 = Column(String(255), nullable=True)
    address_line2 = Column(String(255), nullable=True)
    city = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    postal_code = Column(String(100), nullable=True)
    country = Column(String(100), nullable=True)
    status = Column(Enum(ClientBusinessStatus), default=ClientBusinessStatus.onboarding, nullable=False)
    reply_tone = Column(String(30), default="friendly")
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    # Relationships
    agency = relationship("Agency", back_populates="client_businesses")
    users = relationship(
        "User", back_populates="client_business", foreign_keys="[User.client_business_id]"
    )
    created_by = relationship("User", foreign_keys=[created_by_user_id])

    __table_args__ = (Index("ix_client_businesses_agency_status", "agency_id", "status"),)
