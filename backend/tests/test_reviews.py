"""Tests for the AI review responder (Module 8):
app/services/review_service.py + app/routers/reviews.py.

`call_ai_and_log` is monkeypatched at the point it's imported into
review_service. `google_business.list_reviews`/`reply_to_review` (accessed
via `review_service.google_business.*`, since review_service does
`from app.integrations import google_business`) and
`review_service.gbp_oauth_service.get_valid_access_token` are monkeypatched
so no real network call happens.

The two-gate rule (approve then send, never combined/skipped) is the
single most safety-critical behavior here per the PRP's KEY DESIGN
CONSTRAINTS — see the explicit negative tests below.
"""

import json
from datetime import datetime, timezone

import pytest

from app.models.ai_generation_log import AiGenerationLog, AiGenerationStatus
from app.models.review import Review, ReviewSentiment
from app.models.review_reply import ReviewReply, ReviewReplyAuthor, ReviewReplyStatus
from app.services import review_service

_VALID_REPLY_CONTENT = json.dumps({"reply": "Thanks so much for the kind words!"})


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
        output_payload={"content": _VALID_REPLY_CONTENT},
        tokens_used=8,
        latency_ms=4,
        status=AiGenerationStatus.success,
        error_message=None,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return _VALID_REPLY_CONTENT, log


def _make_review(db, gbp_location, rating=5, comment="Great service!", google_review_id="reviews/1") -> Review:
    review = Review(
        gbp_location_id=gbp_location.id,
        google_review_id=google_review_id,
        reviewer_name="Alice",
        rating=rating,
        comment=comment,
        review_time=datetime.now(timezone.utc),
        sentiment=review_service.classify_sentiment(rating),
        synced_at=datetime.now(timezone.utc),
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def _draft_reply(client, monkeypatch, auth_headers, user, review_id):
    monkeypatch.setattr(review_service, "call_ai_and_log", _fake_call_ai_and_log_success)
    return client.post(f"/api/v1/ai/reviews/{review_id}/draft-reply", headers=auth_headers(user))


# ---------------------------------------------------------------------------
# classify_sentiment — pure mapping, no mocking
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("rating,expected", [(5, ReviewSentiment.positive), (4, ReviewSentiment.positive)])
def test_classify_sentiment_positive(rating, expected):
    assert review_service.classify_sentiment(rating) == expected


def test_classify_sentiment_neutral():
    assert review_service.classify_sentiment(3) == ReviewSentiment.neutral


@pytest.mark.parametrize("rating,expected", [(2, ReviewSentiment.negative), (1, ReviewSentiment.negative)])
def test_classify_sentiment_negative(rating, expected):
    assert review_service.classify_sentiment(rating) == expected


# ---------------------------------------------------------------------------
# draft_reply
# ---------------------------------------------------------------------------
def test_draft_reply_creates_pending_approval(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    resp = _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "pending_approval"
    assert body["draft_text"] == "Thanks so much for the kind words!"
    assert body["drafted_by"] == "ai"


def test_draft_reply_cross_tenant_forbidden(
    client, db, monkeypatch, auth_headers, test_agency_b_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    resp = _draft_reply(client, monkeypatch, auth_headers, test_agency_b_owner, review.id)
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# send_reply — THE TWO-GATE RULE: send requires status == approved
# ---------------------------------------------------------------------------
def test_send_reply_on_pending_approval_fails_409_proving_the_gate(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 409


def test_send_reply_on_draft_status_fails_409(
    client, db, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    reply = ReviewReply(
        review_id=review.id,
        draft_text="A manually drafted reply, never submitted for approval.",
        status=ReviewReplyStatus.draft,
        drafted_by=ReviewReplyAuthor.human,
    )
    db.add(reply)
    db.commit()

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 409


def test_send_reply_requires_agency_role_client_owner_forbidden(
    client, db, auth_headers, test_client_owner, test_client_business, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    reply = ReviewReply(
        review_id=review.id,
        draft_text="Approved reply text.",
        status=ReviewReplyStatus.approved,
        drafted_by=ReviewReplyAuthor.ai,
    )
    db.add(reply)
    db.commit()

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_client_owner)
    )
    assert resp.status_code == 403


def test_send_reply_succeeds_after_approve(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)

    approve_resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/approve", headers=auth_headers(test_agency_owner)
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_reply_to_review(access_token, review_resource_name, reply_text):
        return {"comment": reply_text}

    monkeypatch.setattr(
        review_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(review_service.google_business, "reply_to_review", _fake_reply_to_review)

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "sent"

    db.refresh(review)
    assert review.is_replied is True


def test_send_reply_google_failure_marks_failed_not_sent(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    client.post(f"/api/v1/reviews/{review.id}/reply/approve", headers=auth_headers(test_agency_owner))

    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_reply_to_review_fails(access_token, review_resource_name, reply_text):
        raise RuntimeError("Google API is down")

    monkeypatch.setattr(
        review_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(review_service.google_business, "reply_to_review", _fake_reply_to_review_fails)

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 502

    stored = db.query(ReviewReply).filter(ReviewReply.review_id == review.id).first()
    assert stored.status == ReviewReplyStatus.failed
    assert "Google API is down" in stored.error_message


def test_send_reply_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    reply = ReviewReply(
        review_id=review.id,
        draft_text="Approved reply text.",
        status=ReviewReplyStatus.approved,
        drafted_by=ReviewReplyAuthor.ai,
    )
    db.add(reply)
    db.commit()

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/send", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_draft_reply_conflicts_when_pending_approval_already_exists(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    first = _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    assert first.status_code == 200

    second = _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    assert second.status_code == 409


def test_draft_reply_redrafts_after_rejection(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    client.post(f"/api/v1/reviews/{review.id}/reply/reject", headers=auth_headers(test_agency_owner))

    redraft = _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)
    assert redraft.status_code == 200
    assert redraft.json()["status"] == "pending_approval"

    # Still exactly one reply row for this review (updated in place, not a
    # second row).
    replies = db.query(ReviewReply).filter(ReviewReply.review_id == review.id).all()
    assert len(replies) == 1


# ---------------------------------------------------------------------------
# edit_reply
# ---------------------------------------------------------------------------
def test_edit_reply_sets_edited_text(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)

    resp = client.put(
        f"/api/v1/reviews/{review.id}/reply",
        json={"edited_text": "A human-edited version of the reply."},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["edited_text"] == "A human-edited version of the reply."


def test_edit_reply_cross_tenant_forbidden(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_agency_b_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)

    resp = client.put(
        f"/api/v1/reviews/{review.id}/reply",
        json={"edited_text": "Hijacked"},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# approve_reply / reject_reply
# ---------------------------------------------------------------------------
def test_approve_reply_requires_pending_approval_status(
    client, db, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    reply = ReviewReply(
        review_id=review.id, draft_text="draft", status=ReviewReplyStatus.draft, drafted_by=ReviewReplyAuthor.human
    )
    db.add(reply)
    db.commit()

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/approve", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 409


def test_reject_reply_sets_rejected_status(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    review = _make_review(db, test_gbp_location)
    _draft_reply(client, monkeypatch, auth_headers, test_agency_owner, review.id)

    resp = client.post(
        f"/api/v1/reviews/{review.id}/reply/reject", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


# ---------------------------------------------------------------------------
# list_reviews / get_review + tenant isolation on reads
# ---------------------------------------------------------------------------
def test_list_reviews_filters_by_sentiment(client, db, auth_headers, test_agency_owner, test_gbp_location):
    _make_review(db, test_gbp_location, rating=5, google_review_id="reviews/pos")
    _make_review(db, test_gbp_location, rating=1, google_review_id="reviews/neg")

    resp = client.get(
        f"/api/v1/reviews?location_id={test_gbp_location.id}&sentiment=negative",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["sentiment"] == "negative"


def test_list_reviews_invalid_sentiment_returns_400(
    client, db, auth_headers, test_agency_owner, test_gbp_location
):
    resp = client.get(
        f"/api/v1/reviews?location_id={test_gbp_location.id}&sentiment=not-a-real-sentiment",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 400


def test_list_reviews_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_gbp_location
):
    _make_review(db, test_gbp_location)
    resp = client.get(
        f"/api/v1/reviews?location_id={test_gbp_location.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_get_review_cross_tenant_forbidden(client, db, auth_headers, test_agency_b_owner, test_gbp_location):
    review = _make_review(db, test_gbp_location)
    resp = client.get(f"/api/v1/reviews/{review.id}", headers=auth_headers(test_agency_b_owner))
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# sync_reviews
# ---------------------------------------------------------------------------
def test_sync_reviews_upserts_and_classifies_sentiment(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_list_reviews(access_token, account_resource_name, location_resource_name):
        return [
            {
                "name": "reviews/abc123",
                "reviewer": {"displayName": "Bob"},
                "starRating": "FIVE",
                "comment": "Loved it!",
                "createTime": "2025-01-01T00:00:00Z",
            }
        ]

    monkeypatch.setattr(
        review_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(review_service.google_business, "list_reviews", _fake_list_reviews)

    resp = client.post(
        f"/api/v1/reviews/sync?location_id={test_gbp_location.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["sentiment"] == "positive"
    assert body[0]["reviewer_name"] == "Bob"


def test_sync_reviews_google_failure_returns_502(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_gbp_location
):
    async def _fake_get_valid_access_token(db, client_business_id):
        return "fake-access-token"

    async def _fake_list_reviews_fails(access_token, account_resource_name, location_resource_name):
        raise RuntimeError("Google is down")

    monkeypatch.setattr(
        review_service.gbp_oauth_service, "get_valid_access_token", _fake_get_valid_access_token
    )
    monkeypatch.setattr(review_service.google_business, "list_reviews", _fake_list_reviews_fails)

    resp = client.post(
        f"/api/v1/reviews/sync?location_id={test_gbp_location.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 502


def test_sync_reviews_requires_agency_role(
    client, db, auth_headers, test_client_owner, test_gbp_location
):
    resp = client.post(
        f"/api/v1/reviews/sync?location_id={test_gbp_location.id}",
        headers=auth_headers(test_client_owner),
    )
    assert resp.status_code == 403
