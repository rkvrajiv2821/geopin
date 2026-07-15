import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, JSON, Text

from app.database import Base
from app.models.base import TimestampMixin


class AuditTrigger(str, enum.Enum):
    manual = "manual"
    scheduled = "scheduled"


class AuditReport(Base, TimestampMixin):
    __tablename__ = "audit_reports"

    id = Column(Integer, primary_key=True, index=True)
    gbp_location_id = Column(
        Integer, ForeignKey("gbp_locations.id", ondelete="CASCADE"), nullable=False, index=True
    )

    overall_score = Column(Integer)
    category_breakdown = Column(JSON, nullable=True)
    issues = Column(JSON, nullable=True)
    snapshot_data = Column(JSON, nullable=True)

    ai_summary = Column(Text, nullable=True)
    generated_at = Column(DateTime(timezone=True))

    triggered_by = Column(Enum(AuditTrigger), nullable=False)
    ai_generation_log_id = Column(Integer, ForeignKey("ai_generation_logs.id"), nullable=True)
