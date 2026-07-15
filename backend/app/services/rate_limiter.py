"""In-memory, per-agency sliding-window rate limiter for AI endpoints.

MVP LIMITATION: this limiter is process-local — state lives in a
module-level dict, so it resets on process restart and does not coordinate
across replicas/workers. A multi-process deployment could therefore allow
up to `RATE_LIMIT_AI_PER_HOUR` calls *per process* rather than globally.
This is an accepted limitation per the PRP for the single-process MVP; a
future iteration should move this to Redis (or similar shared store) if/when
the app runs with more than one worker process.
"""

import time

from app.config import settings
from app.exceptions import RateLimitError

_WINDOW_SECONDS = 3600

# agency_id -> list of monotonic call timestamps within the trailing window.
_call_history: dict[int, list[float]] = {}


def check_ai_rate_limit(agency_id: int) -> None:
    """Raise `RateLimitError` if `agency_id` has exceeded
    `settings.RATE_LIMIT_AI_PER_HOUR` calls in the trailing 60 minutes.

    On success (under the limit), records the current call so it counts
    toward the next check.
    """
    now = time.monotonic()
    cutoff = now - _WINDOW_SECONDS

    timestamps = [t for t in _call_history.get(agency_id, []) if t > cutoff]

    if len(timestamps) >= settings.RATE_LIMIT_AI_PER_HOUR:
        _call_history[agency_id] = timestamps
        raise RateLimitError(
            f"AI rate limit exceeded: {settings.RATE_LIMIT_AI_PER_HOUR} calls per hour"
        )

    timestamps.append(now)
    _call_history[agency_id] = timestamps
