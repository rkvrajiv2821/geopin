import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.base import SoftDeleteMixin, TimestampMixin


class GbpVerificationStatus(str, enum.Enum):
    unverified = "unverified"
    pending = "pending"
    verified = "verified"
    suspended = "suspended"


class GbpSyncStatus(str, enum.Enum):
    not_connected = "not_connected"
    connected = "connected"
    syncing = "syncing"
    error = "error"


class GbpLocation(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "gbp_locations"

    id = Column(Integer, primary_key=True, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_location_id = Column(String(255))
    google_account_id = Column(String(255))
    place_id = Column(String(255), nullable=True)
    business_name = Column(String(200))
    primary_category = Column(String(150), nullable=True)
    additional_categories = Column(JSON, nullable=True)
    verification_status = Column(
        Enum(GbpVerificationStatus), default=GbpVerificationStatus.unverified, nullable=False
    )
    is_primary = Column(Boolean, default=True)
    sync_status = Column(Enum(GbpSyncStatus), default=GbpSyncStatus.not_connected, nullable=False)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    client_business = relationship("ClientBusiness")

    __table_args__ = (
        UniqueConstraint("client_business_id", "google_location_id", name="uq_gbp_location_client_google"),
    )
