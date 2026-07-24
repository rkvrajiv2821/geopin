import enum

from sqlalchemy import (
    Column,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)

from app.database import Base
from app.models.base import TimestampMixin


class AiFeature(str, enum.Enum):
    onboarding_description = "onboarding_description"
    onboarding_categories = "onboarding_categories"
    onboarding_qna = "onboarding_qna"
    review_reply = "review_reply"
    audit_insight = "audit_insight"


class AiGenerationStatus(str, enum.Enum):
    success = "success"
    error = "error"


class AiGenerationLog(Base, TimestampMixin):
    __tablename__ = "ai_generation_logs"

    id = Column(Integer, primary_key=True, index=True)
    agency_id = Column(Integer, ForeignKey("agencies.id"), nullable=False, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id"), nullable=True, index=True
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    feature = Column(Enum(AiFeature), nullable=False)
    provider = Column(String(50))
    model = Column(String(100))
    prompt_version = Column(String(50))

    input_payload = Column(JSON, nullable=True)
    output_payload = Column(JSON, nullable=True)

    tokens_used = Column(Integer, nullable=True)
    latency_ms = Column(Integer, nullable=True)

    status = Column(Enum(AiGenerationStatus), nullable=False)
    error_message = Column(Text, nullable=True)

    __table_args__ = (Index("ix_ai_generation_logs_agency_feature", "agency_id", "feature"),)
