import enum

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, Text

from app.database import Base
from app.models.base import TimestampMixin


class ReviewReplyStatus(str, enum.Enum):
    draft = "draft"
    pending_approval = "pending_approval"
    approved = "approved"
    sent = "sent"
    rejected = "rejected"
    failed = "failed"


class ReviewReplyAuthor(str, enum.Enum):
    ai = "ai"
    human = "human"


class ReviewReply(Base, TimestampMixin):
    __tablename__ = "review_replies"

    id = Column(Integer, primary_key=True, index=True)
    review_id = Column(
        Integer,
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    draft_text = Column(Text, nullable=True)
    edited_text = Column(Text, nullable=True)
    final_text = Column(Text, nullable=True)

    status = Column(Enum(ReviewReplyStatus), default=ReviewReplyStatus.draft, nullable=False)
    drafted_by = Column(Enum(ReviewReplyAuthor), nullable=False)

    approved_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)

    google_reply_synced = Column(Boolean, default=False)
    ai_generation_log_id = Column(Integer, ForeignKey("ai_generation_logs.id"), nullable=True)
    error_message = Column(Text, nullable=True)
