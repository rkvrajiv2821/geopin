import enum

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from app.database import Base
from app.models.base import TimestampMixin


class ReviewSentiment(str, enum.Enum):
    positive = "positive"
    neutral = "neutral"
    negative = "negative"


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    gbp_location_id = Column(
        Integer, ForeignKey("gbp_locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    google_review_id = Column(String(255))

    reviewer_name = Column(String(200), nullable=True)
    reviewer_photo_url = Column(String(500), nullable=True)
    rating = Column(Integer)
    comment = Column(Text, nullable=True)
    review_time = Column(DateTime(timezone=True))

    sentiment = Column(Enum(ReviewSentiment), nullable=True)
    sentiment_score = Column(Float, nullable=True)
    tags = Column(JSON, nullable=True)

    is_replied = Column(Boolean, default=False)
    synced_at = Column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("gbp_location_id", "google_review_id", name="uq_review_location_google"),
    )
