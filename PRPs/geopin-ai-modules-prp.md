# PRP: GeoPin AI — AI Modules

> Implementation blueprint for parallel agent execution. Follow-on to `PRPs/geopin-ai-prp.md` (M1-M3, already built on branch `feat/geopin-ai-foundation`, commit `24eee9d`). This PRP builds directly on top of that existing codebase — it does not re-scaffold the project.

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | GeoPin AI — AI Modules |
| **Type** | SaaS (multi-tenant B2B2C, extends existing tenancy model) |
| **Version** | 1.0 |
| **Created** | 2026-07-14 |
| **Complexity** | High (external AI provider integration, cost/rate-limit risk, human-approval-gate correctness is safety-critical) |
| **Builds on** | `feat/geopin-ai-foundation` (Agency, ClientBusiness, GbpLocation, GbpOAuthToken already exist) |

---

## PRODUCT OVERVIEW

**Description:** Adds the three AI-powered features deferred from the M1-M3 foundation: an AI onboarding assistant that drafts business description/categories/Q&A, an AI review responder that syncs Google reviews and drafts reply text, and an AI profile audit that deterministically scores GBP completeness and generates an optional AI narrative. A shared model-agnostic AI provider layer and an immutable `ai_generation_logs` audit trail back all three. A lightweight in-app notifications module supports approval-needed/sync-error/audit-completed events.

**Value Proposition:** Agencies save hours per client on onboarding copywriting, review management, and profile health checks — while every AI-generated word that reaches Google passes through an explicit, auditable human approval step, keeping agencies safe from AI mistakes damaging a client's real GBP listing.

**MVP Scope:**
- [ ] Model-agnostic AI provider layer (Anthropic/OpenAI) with immutable audit logging on every call
- [ ] AI onboarding assistant: generate → approve → apply (two human gates before Google)
- [ ] Review sync (scheduled + manual) with sentiment tagging on ingest
- [ ] AI review reply: draft → approve → send (two human gates before Google)
- [ ] Deterministic GBP profile scoring + optional AI narrative summary
- [ ] Per-agency rate limiting on all `/ai/*` routes
- [ ] In-app notifications feed
- [ ] Client-portal read-only views for reviews and audits

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ (extends existing `backend/app`) | skills/BACKEND.md |
| Frontend | React + TypeScript + Vite (extends existing `frontend/src`) | skills/FRONTEND.md |
| Database | PostgreSQL + SQLAlchemy + Alembic (new tables, additive migration) | skills/DATABASE.md |
| Auth | Existing JWT + `assert_client_business_access` tenant scoping — unchanged | skills/BACKEND.md |
| AI Provider | Anthropic + OpenAI adapters behind a shared `AIClient` protocol | (new: `backend/app/ai/`) |
| Background jobs | FastAPI `BackgroundTasks` + in-process APScheduler | skills/DEPLOYMENT.md |
| UI | Tailwind + Framer Motion, existing glassmorphism kit (GlassCard, GradientButton, AnimatedInput, AnimatedList, PageWrapper, MeshBackground) | skills/FRONTEND.md |
| Testing | pytest + RTL | skills/TESTING.md |
| Deployment | Docker + GitHub Actions (existing compose stack, no new services) | skills/DEPLOYMENT.md |

---

## DATABASE MODELS

All new tables use `TimestampMixin`. `AiGenerationLog` is append-only (never soft-deleted, no `SoftDeleteMixin`).

### AiGenerationLog (immutable audit trail)
- id, agency_id (FK→agencies, indexed), client_business_id (FK→client_businesses, nullable, indexed), user_id (FK→users, nullable)
- feature: Enum(onboarding_description, onboarding_categories, onboarding_qna, review_reply, audit_insight)
- provider, model, prompt_version, input_payload (JSON), output_payload (JSON)
- tokens_used (nullable), latency_ms (nullable), status: Enum(success, error), error_message (nullable)

### AiOnboardingDraft
- id, client_business_id (FK→client_businesses, indexed)
- input_summary (JSON), generated_description (Text), generated_categories (JSON list[str]), generated_qna (JSON list[{question,answer}])
- status: Enum(draft, approved, rejected, applied)
- reviewed_by_user_id (FK→users, nullable), reviewed_at (nullable), ai_generation_log_id (FK, nullable)

### Review
- id, gbp_location_id (FK→gbp_locations, indexed), google_review_id
- reviewer_name (nullable), reviewer_photo_url (nullable), rating (1-5), comment (Text), review_time
- sentiment: Enum(positive, neutral, negative) nullable, sentiment_score (Float, nullable), tags (JSON list[str])
- is_replied (bool, default False), synced_at
- unique (gbp_location_id, google_review_id)

### ReviewReply
- id, review_id (FK→reviews, unique, indexed)
- draft_text (Text), edited_text (Text, nullable), final_text (Text, nullable)
- status: Enum(draft, pending_approval, approved, sent, rejected, failed)
- drafted_by: Enum(ai, human)
- approved_by_user_id (FK→users, nullable), approved_at (nullable), sent_at (nullable)
- google_reply_synced (bool, default False), ai_generation_log_id (FK, nullable), error_message (nullable)

### AuditReport
- id, gbp_location_id (FK→gbp_locations, indexed)
- overall_score (Integer, 0-100), category_breakdown (JSON), issues (JSON list[{code,severity,message,recommendation}])
- snapshot_data (JSON), ai_summary (Text, nullable), generated_at
- triggered_by: Enum(manual, scheduled), ai_generation_log_id (FK, nullable)

### Notification
- id, user_id (FK→users, indexed), agency_id (FK→agencies, nullable, indexed)
- type: Enum(review_needs_reply, audit_completed, onboarding_invite_accepted, gbp_sync_error, ai_content_ready_for_approval)
- title, message, link_url (nullable), is_read (bool, default False), read_at (nullable)

---

## MODULES

### Module 6: AI Provider Layer (shared infra)
**Agents:** DATABASE-AGENT + BACKEND-AGENT

**New package `backend/app/ai/`:**
| File | Purpose |
|------|---------|
| `client.py` | `AIClient` protocol: `generate(system, prompt, response_schema) -> AIResult` + `get_ai_client(feature)` factory |
| `anthropic_adapter.py` | Anthropic implementation |
| `openai_adapter.py` | OpenAI implementation |
| `prompts.py` | Versioned prompt templates per feature |

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|--------------|
| GET | /ai/generation-logs?client_id=&feature= | List AI call audit trail (agency_owner/admin own agency; platform_admin all) |

**Cross-cutting requirement:** every other module's AI-calling code paths route through this layer — no direct provider SDK calls from feature services.

---

### Module 7: AI Onboarding Assistant
**Agents:** BACKEND-AGENT + FRONTEND-AGENT (depends on Module 6)

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|--------------|
| POST | /ai/onboarding/generate | Trigger generation for a client business |
| GET | /ai/onboarding/drafts/{client_business_id} | List drafts for a client |
| POST | /ai/onboarding/drafts/{id}/approve | Human approves/edits draft content |
| POST | /ai/onboarding/drafts/{id}/apply | Push approved content to Google via existing `gbp_sync` (agency roles only) |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /clients/{id}/onboarding/ai-draft | AiDraftPage | AIDraftPreview, GlassCard, GradientButton |

---

### Module 8: AI Review Responder
**Agents:** BACKEND-AGENT + FRONTEND-AGENT (depends on Module 6; reuses existing `integrations/google_business.py`)

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|--------------|
| GET | /reviews?location_id=&status=&sentiment= | List reviews with filters |
| GET | /reviews/{id} | Review detail incl. reply if any |
| POST | /reviews/sync?location_id= | Manual sync trigger (also runs on APScheduler cadence) |
| POST | /ai/reviews/{review_id}/draft-reply | Generate AI reply draft |
| PUT | /reviews/{id}/reply | Human edits reply text |
| POST | /reviews/{id}/reply/approve | Approve reply for sending |
| POST | /reviews/{id}/reply/reject | Reject/discard AI draft |
| POST | /reviews/{id}/reply/send | Post reply to Google (agency roles only) |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /clients/{id}/reviews | ReviewsListPage | ReviewCard, SentimentBadge |
| /clients/{id}/reviews/{id} | ReviewDetailPage | ReviewReplyEditor |
| /portal/reviews | PortalReviewsPage | ReviewCard (read-only) |

---

### Module 9: AI Profile Audit & Insights
**Agents:** BACKEND-AGENT + FRONTEND-AGENT (depends on Module 6)

**New service:** `services/scoring.py` — pure, deterministic scoring rules/weights, independently testable with no AI dependency.

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|--------------|
| POST | /audits/{location_id}/run | Run a new audit (scoring + optional AI narrative) |
| GET | /audits/{location_id} | List audit history for a location |
| GET | /audits/{location_id}/latest | Most recent report |
| GET | /audits/reports/{id} | Single report detail |
| POST | /ai/audits/{location_id}/generate-insights | Regenerate just the AI narrative for latest report |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /clients/{id}/audit | AuditPage | ScoreGauge, IssueList, TrendChart |
| /portal/audit | PortalAuditPage | ScoreGauge (read-only) |

---

### Module 10: Notifications (supporting)
**Agents:** BACKEND-AGENT + FRONTEND-AGENT (no dependency on Modules 6-9; can build in parallel)

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|--------------|
| GET | /notifications | List current user's notifications |
| PUT | /notifications/{id}/read | Mark one read |
| PUT | /notifications/read-all | Mark all read |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /notifications | NotificationsPage | AnimatedList, bell-icon dropdown in existing layout header |

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (2 agents in parallel)**
- DATABASE-AGENT: All 6 new models (`AiGenerationLog`, `AiOnboardingDraft`, `Review`, `ReviewReply`, `AuditReport`, `Notification`), Alembic migration additive to existing schema
- BACKEND-AGENT: `app/ai/` package (client protocol, both adapters, prompts.py), config additions (`AI_PROVIDER`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, per-feature model env vars, `RATE_LIMIT_AI_PER_HOUR`), in-memory per-agency rate limiter, `ai_generation_logs` write-through helper

**Validation Gate 1:** `alembic upgrade head`, `pip install -r backend/requirements.txt`, import-check the new `app/ai/` package, `docker-compose config`

**Phase 2: Modules (backend + frontend pairs, parallel except where noted)**
- Module 6 wrap-up: `GET /ai/generation-logs` endpoint (BACKEND-AGENT)
- Module 7 (AI Onboarding Assistant): BACKEND-AGENT + FRONTEND-AGENT — **starts after Phase 1 validates**, since it imports `app/ai/`
- Module 8 (AI Review Responder): BACKEND-AGENT + FRONTEND-AGENT — parallel with Module 7, imports `app/ai/` and existing `integrations/google_business.py`
- Module 9 (AI Profile Audit): BACKEND-AGENT + FRONTEND-AGENT — parallel with Modules 7/8; `scoring.py` has no AI dependency and can start immediately, AI-narrative endpoint waits on `app/ai/`
- Module 10 (Notifications): BACKEND-AGENT + FRONTEND-AGENT — fully independent, runs in parallel with all of the above

**Validation Gate 2:** `ruff check backend/`, `npm run lint && npm run type-check` (frontend), `pytest backend/tests/ -k "ai or review or audit or notification"`

**Phase 3: Quality (3 agents in parallel)**
- TEST-AGENT: pytest + RTL tests for all 5 new modules, 80%+ coverage, including negative tests for the approve/apply and approve/send gate sequencing (verify apply/send are unreachable without a prior approve)
- REVIEW-AGENT: Security audit — focus on (a) tenant isolation on all new `client_business_id`/`gbp_location_id`-scoped queries, (b) AI output never trusted unvalidated into a DB column reachable by `dangerouslySetInnerHTML`, (c) rate limiter can't be bypassed, (d) API keys never logged in `ai_generation_logs.input_payload`/`output_payload`
- RESEARCH-AGENT: Verify current Google Business Profile Reviews API contract (reply endpoint shape) and current Anthropic/OpenAI SDK usage patterns via live web search, since these evolve independently of this repo

**Final Validation:** Full backend + frontend test suite, `docker-compose build`, manual smoke test of both approval-gated flows (onboarding apply, review send) with a mocked AI provider

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `pip install -r backend/requirements.txt`, `docker-compose config` |
| 2 | `ruff check backend/`, `npm run lint && npm run type-check` |
| 3 | `pytest --cov --cov-fail-under=80`, `npm test` |
| Final | `docker-compose up -d`, `curl localhost:8000/health` |

---

## ENVIRONMENT VARIABLES

```env
# New additions on top of the existing .env from M1-M3
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
AI_MODEL_ONBOARDING=claude-sonnet-5
AI_MODEL_REVIEW_REPLY=claude-sonnet-5
AI_MODEL_AUDIT_INSIGHTS=claude-sonnet-5
RATE_LIMIT_AI_PER_HOUR=50
```

---

## KEY DESIGN CONSTRAINTS (do not deviate)

1. **No AI output reaches Google without two separate, independently-audited human actions.** Onboarding: `approve` then `apply`. Reviews: `approve` then `send`. A single combined "approve and send" endpoint is out of scope even if it seems more convenient.
2. **Audit scoring is deterministic code, not an AI call.** The AI narrative in `audit_reports.ai_summary` is additive only — `overall_score` and `issues` must be reproducible from `scoring.py` given the same `snapshot_data`, independent of any AI provider.
3. **Every AI provider call goes through `app/ai/client.py` and writes an `ai_generation_logs` row**, success or failure — no feature service calls Anthropic/OpenAI SDKs directly.
4. **Tenant isolation is non-negotiable**: every new service function touching a `client_business_id`- or `gbp_location_id`-scoped row calls the existing `assert_client_business_access()` helper, exactly like M1-M3.
5. **AI-generated text is never rendered via `dangerouslySetInnerHTML`** anywhere in the frontend.

---

## NEXT STEP

Execute with parallel agents:
/execute-prp PRPs/geopin-ai-modules-prp.md
