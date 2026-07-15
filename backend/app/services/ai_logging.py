"""Write-through audit helper for every AI provider call.

Every feature service (onboarding assistant, review responder, audit
insights) MUST call `call_ai_and_log` instead of calling `get_ai_client()`
directly, so an `AiGenerationLog` row is written for every attempt —
success or failure — per PRP constraint #3 (the audit trail must exist
regardless of outcome).
"""

import logging

from sqlalchemy.orm import Session

from app.ai.client import get_ai_client
from app.ai.prompts import PROMPT_VERSION
from app.config import settings
from app.models.ai_generation_log import AiFeature, AiGenerationLog, AiGenerationStatus

logger = logging.getLogger(__name__)

_ERROR_MESSAGE_MAX_LEN = 2000


async def call_ai_and_log(
    db: Session,
    *,
    agency_id: int,
    client_business_id: int | None,
    user_id: int | None,
    feature: AiFeature,
    system: str,
    prompt: str,
    model: str,
) -> tuple[str, AiGenerationLog]:
    """Call the configured AI provider and persist an audit row.

    On success, returns `(content, log_row)` with `log_row.status ==
    AiGenerationStatus.success`.

    On ANY exception raised by the AI client, an `AiGenerationLog` row is
    still created with `status == AiGenerationStatus.error` before the
    original exception is re-raised — the caller decides how to surface the
    failure, but the audit trail must exist regardless of success/failure.

    Never logs raw API keys: only `system`/`prompt`/`content` are written to
    `input_payload`/`output_payload`, which by construction never contain
    provider credentials.
    """
    client = get_ai_client()

    try:
        result = await client.generate(system, prompt, model)
    except Exception as exc:
        error_message = str(exc)[:_ERROR_MESSAGE_MAX_LEN]
        logger.warning(
            "AI generation failed for feature=%s agency_id=%s: %s",
            feature,
            agency_id,
            error_message,
        )
        log_row = AiGenerationLog(
            agency_id=agency_id,
            client_business_id=client_business_id,
            user_id=user_id,
            feature=feature,
            provider=settings.AI_PROVIDER,
            model=model,
            prompt_version=PROMPT_VERSION,
            input_payload={"system": system, "prompt": prompt},
            output_payload=None,
            tokens_used=None,
            latency_ms=None,
            status=AiGenerationStatus.error,
            error_message=error_message,
        )
        db.add(log_row)
        db.commit()
        db.refresh(log_row)
        raise

    log_row = AiGenerationLog(
        agency_id=agency_id,
        client_business_id=client_business_id,
        user_id=user_id,
        feature=feature,
        provider=result.provider,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        input_payload={"system": system, "prompt": prompt},
        output_payload={"content": result.content},
        tokens_used=result.tokens_used,
        latency_ms=result.latency_ms,
        status=AiGenerationStatus.success,
        error_message=None,
    )
    db.add(log_row)
    db.commit()
    db.refresh(log_row)

    return result.content, log_row
