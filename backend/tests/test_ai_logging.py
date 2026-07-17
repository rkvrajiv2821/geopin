"""Tests for app.services.ai_logging.call_ai_and_log — the write-through
audit helper every AI-provider call MUST go through (PRP constraint #3: an
`AiGenerationLog` row is written for every attempt, success or failure).

`app.ai.client.get_ai_client` is monkeypatched (at the point it's imported
into `app.services.ai_logging`) to return a fake object with an async
`generate` method, so no real provider SDK is ever touched.
"""

import asyncio

import pytest

from app.ai.client import AIResult
from app.models.ai_generation_log import AiFeature, AiGenerationLog, AiGenerationStatus
from app.services import ai_logging


class _FakeAiClientSuccess:
    async def generate(self, system: str, prompt: str, model: str) -> AIResult:
        return AIResult(
            content='{"description": "hello"}',
            provider="anthropic",
            model=model,
            tokens_used=42,
            latency_ms=123,
        )


class _FakeAiClientFailure:
    async def generate(self, system: str, prompt: str, model: str) -> AIResult:
        raise RuntimeError("provider is down")


def test_call_ai_and_log_success_creates_success_log(monkeypatch, db, test_agency, test_agency_owner, test_client_business):
    monkeypatch.setattr(ai_logging, "get_ai_client", lambda: _FakeAiClientSuccess())

    content, log_row = asyncio.run(
        ai_logging.call_ai_and_log(
            db,
            agency_id=test_agency.id,
            client_business_id=test_client_business.id,
            user_id=test_agency_owner.id,
            feature=AiFeature.onboarding_description,
            system="system prompt",
            prompt="user prompt",
            model="claude-sonnet-5",
        )
    )

    assert content == '{"description": "hello"}'
    assert log_row.status == AiGenerationStatus.success
    assert log_row.error_message is None
    assert log_row.tokens_used == 42
    assert log_row.latency_ms == 123
    assert log_row.agency_id == test_agency.id
    assert log_row.client_business_id == test_client_business.id
    assert log_row.feature == AiFeature.onboarding_description
    assert log_row.output_payload == {"content": '{"description": "hello"}'}

    stored = db.query(AiGenerationLog).filter(AiGenerationLog.id == log_row.id).first()
    assert stored is not None
    assert stored.status == AiGenerationStatus.success


def test_call_ai_and_log_failure_creates_error_log_and_reraises(
    monkeypatch, db, test_agency, test_agency_owner, test_client_business
):
    monkeypatch.setattr(ai_logging, "get_ai_client", lambda: _FakeAiClientFailure())

    with pytest.raises(RuntimeError, match="provider is down"):
        asyncio.run(
            ai_logging.call_ai_and_log(
                db,
                agency_id=test_agency.id,
                client_business_id=test_client_business.id,
                user_id=test_agency_owner.id,
                feature=AiFeature.review_reply,
                system="system prompt",
                prompt="user prompt",
                model="claude-sonnet-5",
            )
        )

    # The audit row must exist despite the failure (PRP constraint #3).
    logs = db.query(AiGenerationLog).filter(AiGenerationLog.agency_id == test_agency.id).all()
    assert len(logs) == 1
    assert logs[0].status == AiGenerationStatus.error
    assert "provider is down" in logs[0].error_message
    assert logs[0].output_payload is None
    assert logs[0].feature == AiFeature.review_reply


def test_call_ai_and_log_success_with_no_client_business(
    monkeypatch, db, test_agency, test_agency_owner
):
    """client_business_id is nullable on AiGenerationLog — audit_insight
    regeneration etc. always pass one, but the column itself allows None."""
    monkeypatch.setattr(ai_logging, "get_ai_client", lambda: _FakeAiClientSuccess())

    _content, log_row = asyncio.run(
        ai_logging.call_ai_and_log(
            db,
            agency_id=test_agency.id,
            client_business_id=None,
            user_id=test_agency_owner.id,
            feature=AiFeature.audit_insight,
            system="s",
            prompt="p",
            model="claude-sonnet-5",
        )
    )
    assert log_row.client_business_id is None
