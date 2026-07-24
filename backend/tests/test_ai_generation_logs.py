"""Tests for the AI generation log audit trail:
app/services/ai_generation_log_service.py + app/routers/ai.py
(`GET /api/v1/ai/generation-logs`).

Role restriction is explicit in the PRP: agency_owner/agency_admin see only
their own agency's logs, platform_admin sees every agency's logs, and
agency_agent is excluded entirely (403) at the route's `require_role` gate.
"""

from app.models.ai_generation_log import AiFeature, AiGenerationLog, AiGenerationStatus


def _make_log(db, agency_id, feature=AiFeature.onboarding_description, client_business_id=None) -> AiGenerationLog:
    log = AiGenerationLog(
        agency_id=agency_id,
        client_business_id=client_business_id,
        user_id=None,
        feature=feature,
        provider="anthropic",
        model="claude-sonnet-5",
        prompt_version="v1",
        input_payload={"system": "s", "prompt": "p"},
        output_payload={"content": "c"},
        status=AiGenerationStatus.success,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def test_agency_owner_sees_only_own_agency_logs(
    client, db, auth_headers, test_agency, test_agency_owner, test_agency_b
):
    own_log = _make_log(db, test_agency.id)
    _make_log(db, test_agency_b.id)

    resp = client.get("/api/v1/ai/generation-logs", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["id"] == own_log.id
    assert body[0]["agency_id"] == test_agency.id


def test_platform_admin_sees_all_agencies_logs(
    client, db, auth_headers, test_platform_admin, test_agency, test_agency_b
):
    _make_log(db, test_agency.id)
    _make_log(db, test_agency_b.id)

    resp = client.get("/api/v1/ai/generation-logs", headers=auth_headers(test_platform_admin))
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_agency_agent_excluded_403(client, db, auth_headers, test_agency, test_agency_agent):
    _make_log(db, test_agency.id)

    resp = client.get("/api/v1/ai/generation-logs", headers=auth_headers(test_agency_agent))
    assert resp.status_code == 403


def test_client_owner_excluded_403(client, db, auth_headers, test_client_owner, test_agency):
    _make_log(db, test_agency.id)

    resp = client.get("/api/v1/ai/generation-logs", headers=auth_headers(test_client_owner))
    assert resp.status_code == 403


def test_filter_by_client_id(client, db, auth_headers, test_agency, test_agency_owner, test_client_business):
    match = _make_log(db, test_agency.id, client_business_id=test_client_business.id)
    _make_log(db, test_agency.id, client_business_id=None)

    resp = client.get(
        f"/api/v1/ai/generation-logs?client_id={test_client_business.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["id"] == match.id


def test_filter_by_feature(client, db, auth_headers, test_agency, test_agency_owner):
    match = _make_log(db, test_agency.id, feature=AiFeature.review_reply)
    _make_log(db, test_agency.id, feature=AiFeature.audit_insight)

    resp = client.get(
        "/api/v1/ai/generation-logs?feature=review_reply", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["id"] == match.id


def test_filter_by_invalid_feature_returns_400(client, auth_headers, test_agency_owner):
    resp = client.get(
        "/api/v1/ai/generation-logs?feature=not-a-real-feature", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 400
