"""Business logic for the AI Profile Audit & Insights module (Module 9).

The deterministic score/issues/snapshot are the load-bearing part of an
audit (per PRP constraint #2 — reproducible from `scoring.py` given the
same `snapshot_data`, independent of any AI provider). The `AuditReport`
row is created and committed with its deterministic fields populated
BEFORE any AI call is attempted, and the AI-narrative enrichment step is
strictly best-effort: any failure there (rate limit, provider error,
malformed JSON) is logged and swallowed, never allowed to fail the audit
as a whole.
"""

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.ai.prompts import audit_insight_prompt
from app.auth.dependencies import assert_client_business_access
from app.config import settings
from app.exceptions import AppException, NotFoundError
from app.models.ai_generation_log import AiFeature
from app.models.audit_report import AuditReport, AuditTrigger
from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation
from app.models.review import Review
from app.models.user import User
from app.services import scoring
from app.services.ai_logging import call_ai_and_log
from app.services.rate_limiter import check_ai_rate_limit

logger = logging.getLogger(__name__)


class AiInsightParseError(AppException):
    """502 — the AI provider returned content that could not be parsed as
    the JSON shape the audit-insight prompt contract requires."""

    def __init__(self, message: str = "AI returned malformed content"):
        super().__init__(message, "AI_PARSE_ERROR", 502)


def _get_location_or_404(db: Session, location_id: int) -> GbpLocation:
    location = db.query(GbpLocation).filter(GbpLocation.id == location_id).first()
    if location is None:
        raise NotFoundError("GBP location")
    return location


def _get_client_business_or_404(db: Session, client_business_id: int) -> ClientBusiness:
    client_business = (
        db.query(ClientBusiness).filter(ClientBusiness.id == client_business_id).first()
    )
    if client_business is None:
        raise NotFoundError("Client business")
    return client_business


def _assert_access_to_location(db: Session, user: User, location: GbpLocation) -> ClientBusiness:
    client_business = _get_client_business_or_404(db, location.client_business_id)
    assert_client_business_access(user, client_business)
    return client_business


def _get_report_or_404(db: Session, report_id: int) -> AuditReport:
    report = db.query(AuditReport).filter(AuditReport.id == report_id).first()
    if report is None:
        raise NotFoundError("Audit report")
    return report


async def _enrich_with_ai_summary(
    db: Session, current_user: User, client_business: ClientBusiness, report: AuditReport
) -> None:
    """Best-effort AI narrative enrichment. Never raises — any failure is
    logged as a warning and `report.ai_summary` is simply left as-is."""
    try:
        check_ai_rate_limit(current_user.agency_id)

        system, user_prompt = audit_insight_prompt(
            report.overall_score, report.issues or [], client_business.name
        )

        content, log = await call_ai_and_log(
            db,
            agency_id=current_user.agency_id,
            client_business_id=client_business.id,
            user_id=current_user.id,
            feature=AiFeature.audit_insight,
            system=system,
            prompt=user_prompt,
            model=settings.AI_MODEL_AUDIT_INSIGHTS,
        )

        parsed = json.loads(content)
        summary = parsed.get("summary")
        if not isinstance(summary, str):
            raise ValueError("AI response JSON missing string 'summary' key")

        report.ai_summary = summary
        report.ai_generation_log_id = log.id
        db.commit()
        db.refresh(report)
    except Exception as exc:
        logger.warning(
            "AI audit-insight narrative generation skipped for audit_report_id=%s: %s",
            report.id,
            exc,
        )


async def run_audit(
    db: Session,
    current_user: User,
    gbp_location_id: int,
    *,
    generate_ai_summary: bool = True,
) -> AuditReport:
    location = _get_location_or_404(db, gbp_location_id)
    client_business = _assert_access_to_location(db, current_user, location)

    reviews = db.query(Review).filter(Review.gbp_location_id == gbp_location_id).all()

    snapshot = scoring.build_snapshot(location, client_business, reviews)
    overall_score, category_breakdown, issues = scoring.score_snapshot(snapshot)

    report = AuditReport(
        gbp_location_id=gbp_location_id,
        overall_score=overall_score,
        category_breakdown=category_breakdown,
        issues=issues,
        snapshot_data=snapshot,
        ai_summary=None,
        generated_at=datetime.now(timezone.utc),
        triggered_by=AuditTrigger.manual,
        ai_generation_log_id=None,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    logger.info(
        "Generated audit report id=%s for gbp_location_id=%s (score=%s)",
        report.id,
        gbp_location_id,
        overall_score,
    )

    if generate_ai_summary:
        await _enrich_with_ai_summary(db, current_user, client_business, report)

    return report


def list_audits(db: Session, current_user: User, gbp_location_id: int) -> list[AuditReport]:
    location = _get_location_or_404(db, gbp_location_id)
    _assert_access_to_location(db, current_user, location)

    return (
        db.query(AuditReport)
        .filter(AuditReport.gbp_location_id == gbp_location_id)
        .order_by(AuditReport.generated_at.desc())
        .all()
    )


def get_latest_audit(db: Session, current_user: User, gbp_location_id: int) -> AuditReport:
    location = _get_location_or_404(db, gbp_location_id)
    _assert_access_to_location(db, current_user, location)

    report = (
        db.query(AuditReport)
        .filter(AuditReport.gbp_location_id == gbp_location_id)
        .order_by(AuditReport.generated_at.desc())
        .first()
    )
    if report is None:
        raise NotFoundError("Audit report")
    return report


def get_audit_report(db: Session, current_user: User, report_id: int) -> AuditReport:
    report = _get_report_or_404(db, report_id)
    location = _get_location_or_404(db, report.gbp_location_id)
    _assert_access_to_location(db, current_user, location)
    return report


async def regenerate_ai_insights(
    db: Session, current_user: User, gbp_location_id: int
) -> AuditReport:
    """Re-run ONLY the AI-narrative step against the latest report's
    already-stored deterministic score/issues — does not re-score."""
    location = _get_location_or_404(db, gbp_location_id)
    client_business = _assert_access_to_location(db, current_user, location)

    report = (
        db.query(AuditReport)
        .filter(AuditReport.gbp_location_id == gbp_location_id)
        .order_by(AuditReport.generated_at.desc())
        .first()
    )
    if report is None:
        raise NotFoundError("Audit report")

    check_ai_rate_limit(current_user.agency_id)

    system, user_prompt = audit_insight_prompt(
        report.overall_score, report.issues or [], client_business.name
    )

    content, log = await call_ai_and_log(
        db,
        agency_id=current_user.agency_id,
        client_business_id=client_business.id,
        user_id=current_user.id,
        feature=AiFeature.audit_insight,
        system=system,
        prompt=user_prompt,
        model=settings.AI_MODEL_AUDIT_INSIGHTS,
    )

    try:
        parsed = json.loads(content)
        summary = parsed.get("summary")
        if not isinstance(summary, str):
            raise ValueError("AI response JSON missing string 'summary' key")
    except (json.JSONDecodeError, ValueError, AttributeError) as exc:
        logger.warning(
            "AI audit-insight regeneration returned malformed content for "
            "audit_report_id=%s (ai_generation_log_id=%s): %s",
            report.id,
            log.id,
            exc,
        )
        raise AiInsightParseError() from exc

    report.ai_summary = summary
    report.ai_generation_log_id = log.id
    db.commit()
    db.refresh(report)
    logger.info("Regenerated AI insights for audit_report_id=%s", report.id)
    return report
