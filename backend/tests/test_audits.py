"""Tests for the AI Profile Audit & Insights module (Module 9):
app/services/audit_service.py + app/routers/audits.py.

`call_ai_and_log` is monkeypatched at the point it's imported into
audit_service (`app.services.audit_service.call_ai_and_log`).

Two named PRP behaviors get explicit coverage here:
  - AI narrative failure must NEVER fail the whole audit — the deterministic
    score/issues/snapshot are committed before the AI step even runs, and
    `_enrich_with_ai_summary` swallows any exception.
  - `regenerate_ai_insights` updates the SAME report row's `ai_summary`, not
    a new row.
"""

import json

from app.models.ai_generation_log import AiGenerationLog, AiGenerationStatus
from app.models.audit_report import AuditReport
from app.services import audit_service, scoring

_VALID_SUMMARY_CONTENT = json.dumps({"summary": "Your listing looks great overall!"})


async def _fake_call_ai_and_log_success(
    db, *, agency_id, client_business_id, user_id, feature, system, prompt, model
):
    log = AiGenerationLog(
        agency_id=agency_id,
        client_business_id=client_business_id,
        user_id=user_id,
        feature=feature,
        provider="anthropic",
        model=model,
        prompt_version="v1",
        input_payload={"system": system, "prompt": prompt},
        output_payload={"content": _VALID_SUMMARY_CONTENT},
        tokens_used=5,
        latency_ms=3,
        status=AiGenerationStatus.success,
        error_message=None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return _VALID_SUMMARY_CONTENT, log


async def _fake_call_ai_and_log_raises(
    db, *, agency_id, client_business_id, user_id, feature, system, prompt, model
):
    raise RuntimeError("AI provider unavailable")


# ---------------------------------------------------------------------------
# run_audit — deterministic score always created, AI narrative is additive-only
# ---------------------------------------------------------------------------
def test_run_audit_creates_report_with_deterministic_score_even_when_ai_summary_fails(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_client_business, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)

    resp = client.post(
        f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["ai_summary"] is None
    assert body["overall_score"] is not None
    assert 0 <= body["overall_score"] <= 100
    assert body["category_breakdown"] is not None
    assert body["snapshot_data"] is not None

    # Score must exactly match what scoring.py would deterministically produce
    # from the stored snapshot_data.
    expected_score, _breakdown, _issues = scoring.score_snapshot(body["snapshot_data"])
    assert body["overall_score"] == expected_score

    # Exactly one report row was created despite the AI failure.
    reports = db.query(AuditReport).filter(AuditReport.gbp_location_id == test_gbp_location.id).all()
    assert len(reports) == 1


def test_run_audit_with_successful_ai_summary_populates_ai_summary(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_success)

    resp = client.post(
        f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 201
    assert resp.json()["ai_summary"] == "Your listing looks great overall!"


def test_run_audit_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_b_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_success)
    resp = client.post(
        f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# regenerate_ai_insights — updates the SAME report row, not a new one
# ---------------------------------------------------------------------------
def test_regenerate_ai_insights_updates_same_report_row(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    run_resp = client.post(
        f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner)
    )
    report_id = run_resp.json()["id"]
    assert run_resp.json()["ai_summary"] is None

    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_success)
    regen_resp = client.post(
        f"/api/v1/ai/audits/{test_gbp_location.id}/generate-insights",
        headers=auth_headers(test_agency_owner),
    )
    assert regen_resp.status_code == 200
    assert regen_resp.json()["id"] == report_id
    assert regen_resp.json()["ai_summary"] == "Your listing looks great overall!"

    # Still exactly one report row for this location — regeneration must not
    # create a new report.
    reports = db.query(AuditReport).filter(AuditReport.gbp_location_id == test_gbp_location.id).all()
    assert len(reports) == 1
    assert reports[0].id == report_id


def test_regenerate_ai_insights_malformed_content_returns_502(
    client, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    client.post(f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner))

    async def _fake_malformed(db, *, agency_id, client_business_id, user_id, feature, system, prompt, model):
        log = AiGenerationLog(
            agency_id=agency_id,
            client_business_id=client_business_id,
            user_id=user_id,
            feature=feature,
            provider="anthropic",
            model=model,
            prompt_version="v1",
            input_payload={"system": system, "prompt": prompt},
            output_payload={"content": "not json"},
            status=AiGenerationStatus.success,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return "not json", log

    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_malformed)
    resp = client.post(
        f"/api/v1/ai/audits/{test_gbp_location.id}/generate-insights",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 502


def test_regenerate_ai_insights_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    client.post(f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner))

    resp = client.post(
        f"/api/v1/ai/audits/{test_gbp_location.id}/generate-insights",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# list_audits / get_latest_audit / get_audit_report + tenant isolation
# ---------------------------------------------------------------------------
def test_list_and_get_latest_audit(
    client, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    client.post(f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner))
    client.post(f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner))

    list_resp = client.get(
        f"/api/v1/audits/{test_gbp_location.id}", headers=auth_headers(test_agency_owner)
    )
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 2

    latest_resp = client.get(
        f"/api/v1/audits/{test_gbp_location.id}/latest", headers=auth_headers(test_agency_owner)
    )
    assert latest_resp.status_code == 200


def test_get_latest_audit_none_returns_404(client, auth_headers, test_agency_owner, test_gbp_location):
    resp = client.get(
        f"/api/v1/audits/{test_gbp_location.id}/latest", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 404


def test_list_audits_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    client.post(f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner))

    resp = client.get(
        f"/api/v1/audits/{test_gbp_location.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_get_audit_report_by_id_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_gbp_location
):
    monkeypatch.setattr(audit_service, "call_ai_and_log", _fake_call_ai_and_log_raises)
    run_resp = client.post(
        f"/api/v1/audits/{test_gbp_location.id}/run", headers=auth_headers(test_agency_owner)
    )
    report_id = run_resp.json()["id"]

    resp = client.get(
        f"/api/v1/audits/reports/{report_id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403
