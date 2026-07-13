# PRP: GeoPin AI

> Implementation blueprint for parallel agent execution

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | GeoPin AI |
| **Type** | SaaS (multi-tenant B2B2C) |
| **Version** | 1.0 (M1-M3: Foundation, GBP OAuth + Sync, Onboarding + Client Portal) |
| **Created** | 2026-07-13 |
| **Complexity** | High (multi-tenant RBAC, dual OAuth flows, encrypted token storage) |

---

## PRODUCT OVERVIEW

**Description:** An AI-powered Google Business Profile (GBP) onboarding platform for marketing agencies. Agencies manage multiple client businesses, connect and sync each client's Google Business Profile via a dedicated OAuth flow, and onboard clients through tokenized invite links into a limited client portal. This PRP covers the foundational milestones only (M1-M3) — multi-tenant auth/RBAC, agency & client management, GBP OAuth + sync, and the onboarding/client-portal flow. AI features (onboarding content assistant, review responder, profile audit) are explicitly out of scope here and will ship in a follow-on PRP (M4-M6) once this foundation is validated.

**Value Proposition:** Agencies currently onboard and manage client Google Business Profiles manually across scattered logins and spreadsheets. GeoPin AI centralizes multi-client GBP access behind one dashboard with proper tenant isolation, a self-serve client invite flow, and (in the next PRP) AI-assisted content generation — reducing onboarding time and giving clients visibility without giving up control of their listing.

**MVP Scope:**
- [ ] Agency self-signup + multi-tenant role model (platform_admin, agency_owner, agency_admin, agency_agent, client_owner)
- [ ] Agency staff invite + role management
- [ ] Client business CRUD, scoped strictly per agency
- [ ] Separate GBP OAuth flow (distinct from login OAuth) with encrypted token storage
- [ ] GBP location discovery + manual sync
- [ ] Tokenized client onboarding invite + accept flow
- [ ] Client portal (read-only profile/status view, scoped to own business only)
- [ ] Role-aware dashboard shell + routing

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ | skills/BACKEND.md |
| Frontend | React + TypeScript + Vite | skills/FRONTEND.md |
| Database | PostgreSQL + SQLAlchemy | skills/DATABASE.md |
| Auth | JWT + bcrypt + Google OAuth (login) + separate Google OAuth (GBP) | skills/BACKEND.md |
| UI | Tailwind + Framer Motion | skills/FRONTEND.md |
| Testing | pytest + Vitest/RTL | skills/TESTING.md |
| Deployment | Docker Compose + GitHub Actions | skills/DEPLOYMENT.md |

---

## DATABASE MODELS

All models use `TimestampMixin`; mutable business entities also use `SoftDeleteMixin` (per `skills/DATABASE.md`).

### User Model (extended from template)
- id, email (unique), hashed_password (nullable — OAuth-only), full_name, is_active, is_verified, google_id, avatar_url
- `role`: Enum(platform_admin, agency_owner, agency_admin, agency_agent, client_owner)
- `agency_id`: FK -> agencies, nullable, indexed
- `client_business_id`: FK -> client_businesses, nullable, indexed
- created_at, updated_at
- Index: (agency_id, role). Service-layer invariant: agency_id XOR client_business_id, never both.

### RefreshToken
- id, user_id (FK -> users, CASCADE), token_hash, expires_at, revoked_at (nullable)

### Agency
- id, name, slug (unique), owner_user_id (FK -> users)
- plan: String, default "free" (future billing extension point — no billing logic in this PRP)
- logo_url, website, phone, is_active

### ClientBusiness
- id, agency_id (FK -> agencies, CASCADE, indexed)
- name, industry_hint, website_url, phone
- address_line1, address_line2, city, state, postal_code, country
- status: Enum(onboarding, active, paused, churned), default "onboarding"
- reply_tone: String, default "friendly" (used by future AI review responder)
- created_by_user_id (FK -> users)
- Index: (agency_id, status)

### GbpLocation
- id, client_business_id (FK -> client_businesses, CASCADE, indexed)
- google_location_id, google_account_id, place_id (nullable)
- business_name, primary_category, additional_categories (JSON list[str])
- verification_status: Enum(unverified, pending, verified, suspended)
- is_primary: Boolean, default True
- sync_status: Enum(not_connected, connected, syncing, error)
- last_synced_at (nullable)
- Unique: (client_business_id, google_location_id)

### GbpOAuthToken
- id, client_business_id (FK -> client_businesses, CASCADE, indexed)
- connected_by_user_id (FK -> users)
- provider: String, default "google"
- access_token_encrypted, refresh_token_encrypted (Fernet, `TOKEN_ENCRYPTION_KEY` — separate from JWT `SECRET_KEY`)
- token_expiry, scopes
- granted_via: Enum(client_oauth, agency_manager_invite)
- is_active: Boolean, default True

### OnboardingInvite
- id, client_business_id (FK -> client_businesses, indexed), agency_id (FK -> agencies, indexed)
- token: String, unique, indexed (secrets.token_urlsafe)
- email
- status: Enum(pending, opened, completed, expired)
- expires_at (default now + 7 days)
- created_by_user_id (FK -> users)
- completed_at (nullable)

---

## MODULES

### Module 1: Authentication (Extended)
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /auth/register | Agency self-signup — creates agency + agency_owner user in one transaction |
| POST | /auth/login | Password login |
| POST | /auth/refresh | Rotate access token |
| POST | /auth/logout | Revoke refresh token |
| GET | /auth/me | Current user (role, agency_id, client_business_id) |
| GET | /auth/google/login | Initiate login-only OAuth |
| GET | /auth/google/callback | Exchange code, issue JWTs |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /login | LoginPage | AnimatedInput, GradientButton, MeshBackground |
| /register | RegisterPage | AnimatedInput, GradientButton, MeshBackground |
| /profile | ProfilePage | GlassCard, AnimatedInput |

---

### Module 2: Agency & Client Management
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /agencies/{id} | Get own agency |
| PUT | /agencies/{id} | Update agency profile/settings |
| DELETE | /agencies/{id} | Soft-delete agency (agency_owner only) |
| GET | /agencies | List all agencies (platform_admin only) |
| GET | /agencies/{id}/users | List agency staff |
| POST | /agencies/{id}/users/invite | Invite staff member by email |
| PUT | /agencies/{id}/users/{user_id}/role | Change staff sub-role |
| DELETE | /agencies/{id}/users/{user_id} | Remove staff, revoke refresh tokens |
| GET | /clients | List agency's client businesses |
| POST | /clients | Create client business |
| GET | /clients/{id} | Get one (agency: assigned; client_owner: own only) |
| PUT | /clients/{id} | Update |
| DELETE | /clients/{id} | Soft delete |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /agency/settings | AgencySettingsPage | GlassCard, AnimatedInput |
| /agency/staff | AgencyStaffPage | AnimatedList, GlassCard |
| /clients | ClientsListPage | AnimatedList, GlassCard |
| /clients/new | ClientNewPage | ClientForm, AnimatedInput |
| /clients/{id} | ClientDetailPage | GlassCard |
| /clients/{id}/edit | ClientEditPage | ClientForm |

---

### Module 3: GBP OAuth + Sync
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /gbp/locations?client_id={id} | List locations for a client |
| GET | /gbp/locations/{id} | Location detail |
| PUT | /gbp/locations/{id} | Update local metadata |
| POST | /gbp/locations/{id}/sync | Trigger manual sync from Google |
| GET | /gbp/oauth/connect?client_business_id={id} | Return Google consent URL (GBP scopes) |
| GET | /gbp/oauth/callback | Exchange code, store encrypted tokens, discover + upsert locations |
| DELETE | /gbp/oauth/{token_id} | Disconnect / revoke GBP token |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /clients/{id}/gbp | ClientGbpPage | LocationCard, GbpConnectButton |
| /clients/{id}/gbp/connect | GbpConnectPage | GbpConnectButton, MeshBackground |
| /gbp/oauth/callback | GbpConnectCallbackPage | GlassCard |

**Implementation notes (non-negotiable):**
- `auth/gbp_oauth.py` is a **separate module** from `auth/google.py` — dedicated scopes (`https://www.googleapis.com/auth/business.manage`), dedicated redirect URI (`GBP_OAUTH_REDIRECT_URI`), never shares state with login OAuth.
- Tokens are Fernet-encrypted with `TOKEN_ENCRYPTION_KEY` before persisting; decrypted only in-memory inside `gbp_oauth_service`/`gbp_sync`, never logged.
- Support both `granted_via` paths (`client_oauth`, `agency_manager_invite`) in the callback handler.

---

### Module 4: Onboarding Flow + Client Portal
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /onboarding/invites | Create tokenized client invite |
| GET | /onboarding/invites?client_id={id} | List invites for a client |
| GET | /onboarding/invites/{token} | Validate invite (public) |
| POST | /onboarding/invites/{token}/accept | Client sets password, creates client_owner user |
| POST | /onboarding/{client_id}/start | Kick off onboarding wizard (basic info capture) |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /onboarding/invite/{token} | OnboardingInviteAcceptPage | AnimatedInput, MeshBackground (public route) |
| /clients/{id}/onboarding | ClientOnboardingWizardPage | InviteForm, AnimatedList |
| /portal | ClientPortalDashboardPage | GlassCard (client_owner only) |
| /portal/profile | ClientPortalProfilePage | GlassCard (read-only) |

---

### Module 5: Dashboard
**Agents:** FRONTEND-AGENT

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /dashboard | DashboardPage | role-aware: agency staff see client list + GBP sync/verification summary; client_owner redirected to /portal |
| /settings | SettingsPage | GlassCard |

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (4 agents in parallel)**
- DATABASE-AGENT: All 7 models (User extended, RefreshToken, Agency, ClientBusiness, GbpLocation, GbpOAuthToken, OnboardingInvite), Alembic migrations, database.py
- BACKEND-AGENT: main.py, config.py (+ TOKEN_ENCRYPTION_KEY, GBP_OAUTH_* vars), project structure, exceptions.py (+ TenantMismatchError)
- FRONTEND-AGENT: Vite setup, folder structure (components/{gbp,onboarding}, pages/client-portal), base components, AuthContext extended with role/agency_id/client_business_id
- DEVOPS-AGENT: Docker, CI/CD, env files (.env.example with new vars)

**Validation Gate 1:** `alembic upgrade head`, `npm install`, `docker-compose config`

**Phase 2: Modules (backend + frontend parallel per module)**
- Auth Module: extended JWT endpoints (agency-scoped register) + Login/Register/Profile pages
- Agency & Client Management: agency + client CRUD endpoints + staff/client management pages
- GBP OAuth + Sync: dual OAuth flow (`auth/gbp_oauth.py`, distinct from `auth/google.py`), `gbp_oauth_service.py` (encryption), `gbp_sync.py`, `integrations/google_business.py` + GBP connect/status pages
- Onboarding + Client Portal: tokenized invite endpoints + invite-accept flow + client-portal read-only pages
- Dashboard: role-aware dashboard shell

**Validation Gate 2:** `ruff check backend/`, `mypy backend/`, `npm run lint`, `npm run type-check`

**Phase 3: Quality (3 agents in parallel)**
- TEST-AGENT: pytest (tenant-isolation tests are mandatory — verify no cross-agency/cross-client data leakage even with a valid ID from another tenant) + Vitest/RTL, 80%+ coverage
- REVIEW-AGENT: Security audit (token encryption at rest, no token values in logs, CORS, IDOR checks on every `{id}` route), performance review
- RESEARCH-AGENT: Validate Google Business Profile API integration patterns (OAuth scopes, location discovery endpoint) against current Google documentation

**Final Validation:** Full test suite, `docker-compose up -d`, `curl localhost:8000/health`, manual smoke test: register agency → invite staff → create client → connect GBP OAuth → see synced location → create onboarding invite → accept as client → view client portal

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `npm install`, `docker-compose config` |
| 2 | `ruff check backend/`, `npm run type-check` |
| 3 | `pytest --cov --cov-fail-under=80`, `npm test` |
| Final | `docker-compose up -d`, `curl localhost:8000/health` |

---

## ENVIRONMENT VARIABLES

```env
DATABASE_URL=postgresql://user:password@localhost:5432/geopin
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Login OAuth (existing template pattern)
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-secret
FRONTEND_URL=http://localhost:3000
VITE_API_URL=http://localhost:8000

# GBP OAuth (separate flow, Module 3)
GBP_OAUTH_CLIENT_ID=your-gbp-client-id
GBP_OAUTH_CLIENT_SECRET=your-gbp-secret
GBP_OAUTH_REDIRECT_URI=http://localhost:8000/api/v1/gbp/oauth/callback
GBP_API_BASE_URL=https://mybusiness.googleapis.com

# Token encryption (separate key from SECRET_KEY)
TOKEN_ENCRYPTION_KEY=your-fernet-key
```

---

## NEXT STEP

Execute with parallel agents:
/execute-prp PRPs/geopin-ai-prp.md
