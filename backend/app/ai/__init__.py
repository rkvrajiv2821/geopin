"""Shared AI provider layer.

Feature modules (onboarding assistant, review responder, audit insights)
call `app.services.ai_logging.call_ai_and_log` rather than reaching into
this package's client adapters directly, so every AI call is rate-limited
and audit-logged the same way regardless of caller.
"""
