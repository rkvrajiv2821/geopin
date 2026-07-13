from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin


class Agency(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "agencies"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    slug = Column(String(150), unique=True, index=True)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    plan = Column(String(50), default="free")
    logo_url = Column(String(500), nullable=True)
    website = Column(String(255), nullable=True)
    phone = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True)

    # Relationships
    users = relationship(
        "User", back_populates="agency", foreign_keys="[User.agency_id]"
    )
    owner = relationship("User", foreign_keys=[owner_user_id])
    client_businesses = relationship("ClientBusiness", back_populates="agency")
