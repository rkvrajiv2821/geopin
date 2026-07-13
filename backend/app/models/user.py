import enum

from sqlalchemy import Boolean, Column, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import TimestampMixin


class UserRole(str, enum.Enum):
    platform_admin = "platform_admin"
    agency_owner = "agency_owner"
    agency_admin = "agency_admin"
    agency_agent = "agency_agent"
    client_owner = "client_owner"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=True)
    full_name = Column(String(150), nullable=True)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    google_id = Column(String(255), nullable=True, index=True)
    avatar_url = Column(String(500), nullable=True)
    role = Column(Enum(UserRole), default=UserRole.agency_agent, nullable=False)

    agency_id = Column(Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=True, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id", ondelete="CASCADE"), nullable=True, index=True
    )

    # Relationships
    agency = relationship("Agency", back_populates="users", foreign_keys=[agency_id])
    client_business = relationship(
        "ClientBusiness", back_populates="users", foreign_keys=[client_business_id]
    )

    __table_args__ = (Index("ix_users_agency_role", "agency_id", "role"),)
