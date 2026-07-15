import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, JSON, Text

from app.database import Base
from app.models.base import TimestampMixin


class AiOnboardingDraftStatus(str, enum.Enum):
    draft = "draft"
    approved = "approved"
    rejected = "rejected"
    applied = "applied"


class AiOnboardingDraft(Base, TimestampMixin):
    __tablename__ = "ai_onboarding_drafts"

    id = Column(Integer, primary_key=True, index=True)
    client_business_id = Column(
        Integer, ForeignKey("client_businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )

    input_summary = Column(JSON, nullable=True)
    generated_description = Column(Text, nullable=True)
    generated_categories = Column(JSON, nullable=True)
    generated_qna = Column(JSON, nullable=True)

    status = Column(
        Enum(AiOnboardingDraftStatus), default=AiOnboardingDraftStatus.draft, nullable=False
    )

    reviewed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    ai_generation_log_id = Column(Integer, ForeignKey("ai_generation_logs.id"), nullable=True)
