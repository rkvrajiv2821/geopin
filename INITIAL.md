# INITIAL.md - Define Your Product

> Fill this out, then run `/generate-prp INITIAL.md`

---

## PRODUCT

**Name:** GeoPin AI — AI Modules

**Description:** Follow-on PRP to the GeoPin AI foundation (M1-M3, already built on `feat/geopin-ai-foundation`: multi-tenant auth, agency/client management, GBP OAuth + sync, onboarding + client portal). This PRP adds the three AI-powered features that were deliberately deferred: an AI onboarding assistant that drafts business description/categories/Q&A, an AI review responder that syncs Google reviews and drafts reply text, and an AI profile audit that scores GBP completeness/SEO and generates an optional AI narrative summary. Every AI output requires explicit human approval before anything is written back to Google — nothing is auto-published.

**Type:** SaaS (multi-tenant B2B2C — builds directly on the existing Agency/ClientBusiness/GbpLocation tenancy model)

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Backend | FastAPI + Python (extends existing `backend/app`) |
| Frontend | React + TypeScript + Vite (extends existing `frontend/src`) |
| Database | PostgreSQL (new tables only — no changes to existing M1-M3 tables) |
| AI Provider | Model-agnostic adapter layer — Anthropic and OpenAI, selected via `AI_PROVIDER` env var |
| Background jobs | FastAPI `BackgroundTasks` (request-triggered AI calls) + in-process APScheduler (periodic review sync / weekly audits) — no Celery/Redis |
| UI | Tailwind + Framer Motion (existing glassmorphism kit: GlassCard, GradientButton, AnimatedInput, AnimatedList, PageWrapper, MeshBackground) |

---

## MODULES

### Module 6: AI Provider Layer (shared infra)

**Description:** A model-agnostic AI client abstraction so the three AI features aren't hard-coded to one vendor, plus a single immutable audit-log chokepoint every AI call writes through — success or failure.

**New package:** `backend/app/ai/`
```
client.py        - AIClient protocol: generate(system, prompt, response_schema) -> AIResult
anthropic_adapter.py
openai_adapter.py
prompts.py        - versioned prompt templates per feature
```

**Models:**
```
AiGenerationLog (immutable, TimestampMixin only, never soft-deleted):
  - id, agency_id (FK -> agencies, indexed), client_business_id (FK -> client_businesses, nullable, indexed)
  - user_id (FK -> users, nullable)
  - feature: Enum(onboarding_description, onboarding_categories, onboarding_qna, review_reply, audit_insight)
  - provider, model, prompt_version
  - input_payload (JSON), output_payload (JSON)
  - tokens_used (nullable), latency_ms (nullable)
  - status: Enum(success, error), error_message (nullable)
  - created_at, updated_at
```

**Config additions:** `AI_PROVIDER` (anthropic|openai), `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `AI_MODEL_ONBOARDING`, `AI_MODEL_REVIEW_REPLY`, `AI_MODEL_AUDIT_INSIGHTS`, `RATE_LIMIT_AI_PER_HOUR`.

**Endpoints:** `GET /ai/generation-logs?client_id=&feature=` — agency_owner/admin (own agency) or platform_admin (all agencies).

---

### Module 7: AI Onboarding Assistant

**Description:** Generates a draft business description, suggested categories, and Q&A seed content from the client business's name, website, and category hints. Two distinct human-gated steps before anything reaches Google: `approve` (agency or client reviews/edits the draft) then a separate `apply` call that pushes the approved content to the GBP location via the existing `gbp_sync` service.

**Models:**
```
AiOnboardingDraft:
  - id, client_business_id (FK -> client_businesses, indexed)
  - input_summary (JSON — name/website/category hints used as input)
  - generated_description (Text)
  - generated_categories (JSON list[str])
  - generated_qna (JSON list[{question, answer}])
  - status: Enum(draft, approved, rejected, applied)
  - reviewed_by_user_id (FK -> users, nullable), reviewed_at (nullable)
  - ai_generation_log_id (FK -> ai_generation_logs, nullable)
  - created_at, updated_at
```

**Endpoints:**
```
POST   /ai/onboarding/generate                   - Trigger generation for a client business
GET    /ai/onboarding/drafts/{client_business_id} - List drafts for a client
POST   /ai/onboarding/drafts/{id}/approve         - Human approves/edits draft content
POST   /ai/onboarding/drafts/{id}/apply           - Push approved content to Google (agency roles only)
```

**Pages:**
```
/clients/{id}/onboarding/ai-draft   - AI draft preview/edit panel, wired into existing onboarding wizard
```

---

### Module 8: AI Review Responder

**Description:** Scheduled sync pulls new Google reviews for each connected `GbpLocation` via the existing `integrations/google_business.py` client. Reviews are tagged with sentiment on ingest (internal-only, no approval needed). Reply drafting is user-initiated and uses the client's `reply_tone`. Human must edit/approve, then a separate agency-only `send` call posts the reply to Google. AI output is never auto-sent.

**Models:**
```
Review:
  - id, gbp_location_id (FK -> gbp_locations, indexed)
  - google_review_id, reviewer_name (nullable), reviewer_photo_url (nullable)
  - rating (1-5), comment (Text)
  - review_time
  - sentiment: Enum(positive, neutral, negative), nullable
  - sentiment_score (Float, nullable)
  - tags (JSON list[str])
  - is_replied: Boolean, default False
  - synced_at
  - created_at, updated_at
  # unique (gbp_location_id, google_review_id)

ReviewReply:
  - id, review_id (FK -> reviews, unique, indexed)
  - draft_text (Text), edited_text (Text, nullable), final_text (Text, nullable)
  - status: Enum(draft, pending_approval, approved, sent, rejected, failed)
  - drafted_by: Enum(ai, human)
  - approved_by_user_id (FK -> users, nullable), approved_at (nullable), sent_at (nullable)
  - google_reply_synced: Boolean, default False
  - ai_generation_log_id (FK -> ai_generation_logs, nullable)
  - error_message (nullable)
  - created_at, updated_at
```

**Endpoints:**
```
GET    /reviews?location_id=&status=&sentiment=   - List reviews with filters
GET    /reviews/{id}                              - Review detail incl. reply if any
POST   /reviews/sync?location_id=                 - Manual sync trigger (also runs on APScheduler cadence)
POST   /ai/reviews/{review_id}/draft-reply         - Generate AI reply draft
PUT    /reviews/{id}/reply                         - Human edits reply text
POST   /reviews/{id}/reply/approve                 - Approve reply for sending
POST   /reviews/{id}/reply/reject                  - Reject/discard AI draft
POST   /reviews/{id}/reply/send                    - Post reply to Google (agency roles only)
```

**Pages:**
```
/clients/{id}/reviews          - Review list with sentiment badges, filters
/clients/{id}/reviews/{id}     - Review detail + reply editor/approve/send flow
/portal/reviews                - Client-portal read-only review view (own business only)
```

---

### Module 9: AI Profile Audit & Insights

**Description:** Deterministic completeness/SEO/verification/photos/posting-cadence/review-response-rate scoring (not AI) against a `GbpLocation`, producing an `overall_score` and a structured `issues` list. An optional AI narrative layer turns the issue list into a friendly, prioritized summary. Read-only — never written back to Google — but the UI must clearly label the narrative as "AI-generated."

**Models:**
```
AuditReport:
  - id, gbp_location_id (FK -> gbp_locations, indexed)
  - overall_score (Integer, 0-100)
  - category_breakdown (JSON)
  - issues (JSON list[{code, severity, message, recommendation}])
  - snapshot_data (JSON — raw metrics used for scoring)
  - ai_summary (Text, nullable)
  - generated_at
  - triggered_by: Enum(manual, scheduled)
  - ai_generation_log_id (FK -> ai_generation_logs, nullable)
  - created_at, updated_at
```

**New service:** `services/scoring.py` — pure, deterministic scoring rules/weights (no AI dependency, independently testable).

**Endpoints:**
```
POST   /audits/{location_id}/run                     - Run a new audit (scoring + optional AI narrative)
GET    /audits/{location_id}                          - List audit history for a location
GET    /audits/{location_id}/latest                   - Most recent report
GET    /audits/reports/{id}                            - Single report detail
POST   /ai/audits/{location_id}/generate-insights      - Regenerate just the AI narrative for latest report
```

**Pages:**
```
/clients/{id}/audit             - Score gauge, issue list, trend chart (agency view)
/portal/audit                   - Client-portal read-only audit view (own business only)
```

---

### Module 10: Notifications (supporting)

**Description:** Lightweight in-app feed so agency staff and clients know when AI content needs approval, a sync fails, or an audit completes. Minimal scope — no email/push in this PRP.

**Models:**
```
Notification:
  - id, user_id (FK -> users, indexed), agency_id (FK -> agencies, nullable, indexed)
  - type: Enum(review_needs_reply, audit_completed, onboarding_invite_accepted, gbp_sync_error, ai_content_ready_for_approval)
  - title, message, link_url (nullable)
  - is_read: Boolean, default False, read_at (nullable)
  - created_at, updated_at
```

**Endpoints:**
```
GET   /notifications             - List current user's notifications
PUT   /notifications/{id}/read   - Mark one read
PUT   /notifications/read-all    - Mark all read
```

**Pages:** `/notifications` (bell icon + dropdown in existing layout, plus full list page)

---

## MVP SCOPE

Must Have:
- [x] Model-agnostic AI provider layer with immutable `ai_generation_logs` audit trail on every call (success or error)
- [x] AI onboarding assistant: generate -> human approve/edit -> separate human-gated apply-to-Google step
- [x] Scheduled + manual review sync; sentiment tagging on ingest
- [x] AI review reply drafting -> human edit/approve -> separate human-gated send-to-Google step
- [x] Deterministic GBP profile scoring (not AI) + optional AI narrative summary, clearly labeled AI-generated
- [x] Per-agency rate limiting on all `/ai/*` routes (in-memory limiter, no Redis)
- [x] In-app notifications for approval-needed / sync-error / audit-completed events
- [x] Client-portal read-only views for reviews and audits, scoped to own business only

Explicitly Out of Scope for this PRP:
- Stripe billing
- Celery/Redis migration (APScheduler + BackgroundTasks remains sufficient at this scale)
- Email/push notification delivery (in-app feed only)
- Any AI output auto-published to Google without an explicit human approval step

---

## ACCEPTANCE CRITERIA

- [ ] Every `/ai/*` call writes exactly one `ai_generation_logs` row (success or error), with no path that calls the AI provider without logging
- [ ] AI onboarding draft cannot reach Google without two separate calls: `approve` then `apply`, each independently auditable
- [ ] AI review reply cannot reach Google without two separate calls: `approve` then `send`, each independently auditable
- [ ] Profile audit `overall_score` and `issues` are produced by deterministic scoring code with no AI dependency (AI narrative is additive/optional and clearly labeled in the UI)
- [ ] `/ai/*` routes are rate-limited per agency; exceeding the limit returns a clear error, not a silent failure
- [ ] Client-portal users can view reviews/audits for their own business only — no cross-tenant access even with a guessed valid ID
- [ ] Malformed AI provider output is rejected via Pydantic schema validation, never persisted as-is
- [ ] AI-generated text is rendered as plain text on the frontend (no `dangerouslySetInnerHTML` on any AI-sourced field)
- [ ] 80%+ test coverage
- [ ] Docker builds successfully (docker-compose: db, backend, frontend) with the new modules included

---

## RUN

```bash
/generate-prp INITIAL.md
/execute-prp PRPs/[name]-prp.md
```
