"""Tests for the in-memory per-agency AI rate limiter
(app/services/rate_limiter.py).

The limiter keeps state in a module-level dict (`_call_history`), so every
test explicitly clears it first (via the `_clean_rate_limiter` autouse
fixture below) to avoid cross-test pollution within the same process.
"""

import pytest

from app.config import settings
from app.exceptions import RateLimitError
from app.services import rate_limiter


@pytest.fixture(autouse=True)
def _clean_rate_limiter():
    rate_limiter._call_history.clear()
    yield
    rate_limiter._call_history.clear()


def test_allows_calls_under_the_limit(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AI_PER_HOUR", 3)

    # Should not raise for the first 3 calls (at the limit, not over it).
    rate_limiter.check_ai_rate_limit(agency_id=1)
    rate_limiter.check_ai_rate_limit(agency_id=1)
    rate_limiter.check_ai_rate_limit(agency_id=1)


def test_raises_once_limit_exceeded(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AI_PER_HOUR", 3)

    rate_limiter.check_ai_rate_limit(agency_id=1)
    rate_limiter.check_ai_rate_limit(agency_id=1)
    rate_limiter.check_ai_rate_limit(agency_id=1)

    with pytest.raises(RateLimitError):
        rate_limiter.check_ai_rate_limit(agency_id=1)


def test_different_agency_is_unaffected(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AI_PER_HOUR", 2)

    rate_limiter.check_ai_rate_limit(agency_id=1)
    rate_limiter.check_ai_rate_limit(agency_id=1)
    with pytest.raises(RateLimitError):
        rate_limiter.check_ai_rate_limit(agency_id=1)

    # Agency 2 has made no calls yet — must not be affected by agency 1's
    # exhausted limit.
    rate_limiter.check_ai_rate_limit(agency_id=2)
    rate_limiter.check_ai_rate_limit(agency_id=2)
    with pytest.raises(RateLimitError):
        rate_limiter.check_ai_rate_limit(agency_id=2)


def test_rate_limit_error_has_expected_shape(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_AI_PER_HOUR", 1)
    rate_limiter.check_ai_rate_limit(agency_id=1)

    with pytest.raises(RateLimitError) as exc_info:
        rate_limiter.check_ai_rate_limit(agency_id=1)

    assert exc_info.value.status_code == 429
    assert exc_info.value.code == "RATE_LIMIT_EXCEEDED"
