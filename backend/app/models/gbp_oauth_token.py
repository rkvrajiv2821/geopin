import enum

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import TimestampMixin


class GbpTokenGrantSource(str, enum.Enum):
    client_oauth = "client_oauth"
    agency_manager_invite = "agency_manager_invite"


class GbpOAuthToken(Base, TimestampMixin):
    __tablename__ = "gbp_oauth_tokens"

    id = Column(Integer, primary_key=True, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connected_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    provider = Column(String(20), default="google")
    access_token_encrypted = Column(Text, nullable=False)
    refresh_token_encrypted = Column(Text, nullable=False)
    token_expiry = Column(DateTime(timezone=True), nullable=True)
    scopes = Column(Text, nullable=True)
    granted_via = Column(Enum(GbpTokenGrantSource), nullable=True)
    is_active = Column(Boolean, default=True)

    # Relationships
    client_business = relationship("ClientBusiness")
    connected_by = relationship("User", foreign_keys=[connected_by_user_id])
