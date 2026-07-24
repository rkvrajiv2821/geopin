"""Tests for the AI onboarding assistant (Module 7):
app/services/ai_onboarding_service.py + app/routers/ai_onboarding.py.

`call_ai_and_log` is monkeypatched at the point it's imported into
ai_onboarding_service (`app.services.ai_onboarding_service.call_ai_and_log`)
to return canned valid JSON content matching the onboarding schema, so no
real AI provider call happens. `update_location_profile` (imported directly
into ai_onboarding_service from app.integrations.google_business) and
`gbp_oauth_service.get_valid_access_token` are likewise monkeypatched for
the `apply` tests so no real network call to Google happens either.

The two-gate rule (approve then apply, never combined/skipped) is the
single most safety-critical behavior here per the PRP's KEY DESIGN
CONSTRAINTS — see the explicit negative tests below.
"""

import json

from app.models.ai_generation_log import AiGenerationLog, AiGenerationStatus
from app.models.ai_onboarding_draft import AiOnboardingDraft, AiOnboardingDraftStatus
from app.services import ai_onboarding_service

_VALID_CONTENT = json.dumps(
    {
        "description": "Joe's Pizza serves fresh, hand-tossed pizza in a cozy setting.",
        "categories": ["Pizza Restaurant", "Italian Restaurant", "Takeout Restaurant"],
        "qna": [
            {"question": "Do you deliver?", "answer": "Yes, within 5 miles."},
            {"question": "Are you open on weekends?", "answer": "Yes, 11am-11pm."},
        ],
    }
)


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
        output_payload={"content": _VALID_CONTENT},
        tokens_used=10,
        latency_ms=5,
        status=AiGenerationStatus.success,
        error_message=None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return _VALID_CONTENT, log


async def _fake_call_ai_and_log_malformed(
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
        output_payload={"content": "not valid json at all"},
        tokens_used=10,
        latency_ms=5,
        status=AiGenerationStatus.success,
        error_message=None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return "not valid json at all", log


def _generate(client, monkeypatch, auth_headers, user, client_business_id, fake=_fake_call_ai_and_log_success):
    monkeypatch.setattr(ai_onboarding_service, "call_ai_and_log", fake)
    return client.post(
        f"/api/v1/ai/onboarding/generate?client_business_id={client_business_id}",
        headers=auth_headers(user),
    )


# ---------------------------------------------------------------------------
# generate
# ---------------------------------------------------------------------------
def test_generate_creates_draft_in_draft_status(
    client, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    resp = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "draft"
    assert body["client_business_id"] == test_client_business.id
    assert body["generated_description"].startswith("Joe's Pizza")
    assert len(body["generated_categories"]) == 3
    assert len(body["generated_qna"]) == 2
    assert body["ai_generation_log_id"] is not None


def test_generate_malformed_ai_output_returns_502(
    client, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    resp = _generate(
        client,
        monkeypatch,
        auth_headers,
        test_agency_owner,
        test_client_business.id,
        fake=_fake_call_ai_and_log_malformed,
    )
    assert resp.status_code == 502
    # No draft should have been persisted for malformed AI output.
    assert resp.json()["code"] == "AI_PARSE_ERROR"


def test_generate_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_b_owner, test_client_business
):
    resp = _generate(client, monkeypatch, auth_headers, test_agency_b_owner, test_client_business.id)
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# approve
# ---------------------------------------------------------------------------
def test_approve_requires_draft_status(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve",
        json={},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"

    # Approving an already-approved draft must fail (409) — proves approve
    # cannot be called twice / applied to a non-draft-status row.
    resp2 = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve",
        json={},
        headers=auth_headers(test_agency_owner),
    )
    assert resp2.status_code == 409


def test_approve_applies_human_edits(
    client, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve",
        json={"edited_description": "Human-edited description."},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["generated_description"] == "Human-edited description."


def test_approve_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_client_business
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve",
        json={},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# apply — THE TWO-GATE RULE: apply requires status == approved
# ---------------------------------------------------------------------------
def test_apply_on_draft_status_fails_409_proving_the_gate(
    client, monkeypatch, auth_headers, test_agency_owner, test_client_business, test_gbp_location
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]
    assert gen.json()["status"] == "draft"

    # Never approved — apply must be rejected, proving approve->apply cannot
    # be skipped or combined (PRP KEY DESIGN CONSTRAINT #1).
    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 409

    draft = client.get(
        f"/api/v1/ai/onboarding/drafts/{test_client_business.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert draft.json()[0]["status"] == "draft"


def test_apply_on_approved_draft_succeeds_and_transitions_to_applied(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_client_business, test_gbp_location
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]

    approve_resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve",
        json={},
        headers=auth_headers(test_agency_owner),
    )
    assert approve_resp.json()["status"] == "approved"

    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_update_location_profile(access_token, location_resource_name, description, categories):
        return {"name": location_resource_name}

    monkeypatch.setattr(
        ai_onboarding_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(
        ai_onboarding_service, "update_location_profile", _fake_update_location_profile
    )

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "applied"

    stored = db.query(AiOnboardingDraft).filter(AiOnboardingDraft.id == draft_id).first()
    assert stored.status == AiOnboardingDraftStatus.applied


def test_apply_twice_fails_second_time(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_client_business, test_gbp_location
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]
    client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve", json={}, headers=auth_headers(test_agency_owner)
    )

    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_update_location_profile(access_token, location_resource_name, description, categories):
        return {}

    monkeypatch.setattr(
        ai_onboarding_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(ai_onboarding_service, "update_location_profile", _fake_update_location_profile)

    first = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply", headers=auth_headers(test_agency_owner)
    )
    assert first.status_code == 200

    second = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply", headers=auth_headers(test_agency_owner)
    )
    assert second.status_code == 409


def test_apply_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_client_business, test_gbp_location
):
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]
    client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve", json={}, headers=auth_headers(test_agency_owner)
    )

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_apply_without_primary_gbp_location_returns_404(
    client, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    """No test_gbp_location fixture used here — the client business has no
    primary GBP location at all, so apply must 404 rather than push to an
    address that doesn't exist."""
    gen = _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)
    draft_id = gen.json()["id"]
    client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/approve", json={}, headers=auth_headers(test_agency_owner)
    )

    resp = client.post(
        f"/api/v1/ai/onboarding/drafts/{draft_id}/apply",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# list_drafts
# ---------------------------------------------------------------------------
def test_list_drafts_cross_tenant_forbidden(
    client, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_client_business
):
    _generate(client, monkeypatch, auth_headers, test_agency_owner, test_client_business.id)

    resp = client.get(
        f"/api/v1/ai/onboarding/drafts/{test_client_business.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403
