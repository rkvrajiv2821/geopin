# INITIAL.md - Define Your Product

> Fill this out, then run `/generate-prp INITIAL.md`

---

## PRODUCT

**Name:** GeoPin AI

**Description:** An AI-powered Google Business Profile (GBP) onboarding platform for marketing agencies. Agencies manage multiple client businesses, connect and sync each client's Google Business Profile via OAuth, and use AI to draft onboarding content, review replies, and profile audits. Each client business owner also gets a limited read/approve portal login. This PRP covers the foundational milestones (M1-M3): multi-tenant auth, agency/client management, GBP OAuth + sync, and the onboarding/client-portal flow. AI features (onboarding assistant, review responder, profile audit) are deliberately excluded — they will be built in a follow-on PRP.

**Type:** SaaS (multi-tenant B2B2C — agencies are the tenant, client businesses are sub-accounts)

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Backend | FastAPI + Python |
| Frontend | React + TypeScript + Vite |
| Database | PostgreSQL |
| Auth | JWT + Google OAuth (two separate OAuth flows — see Module 3) |
| UI | Tailwind + Framer Motion |
| Payments | None (deferred post-MVP; only a `plan` column placeholder on `agencies`) |

---

## MODULES

### Module 1: Authentication (Extended)

**Description:** Extends the built-in JWT + Google OAuth login with multi-tenancy: every user belongs to exactly one agency (as staff) or exactly one client business (as a client-portal viewer), never both.

**Models:**
```
User (extended):
  - id, email (unique), hashed_password (nullable — OAuth-only users), full_name
  - is_active, is_verified, google_id, avatar_url
  - role: Enum(platform_admin, agency_owner, agency_admin, agency_agent, client_owner)
  - agency_id (FK -> agencies, nullable, indexed)
  - client_business_id (FK -> client_businesses, nullable, indexed)
  - created_at, updated_at
  # invariant enforced in service layer: agency_id XOR client_business_id, never both

RefreshToken:
  - id, user_id (FK), token_hash, expires_at, revoked_at (nullable)
  - created_at, updated_at
```

**Endpoints:**
- POST /auth/register — agency self-signup; creates an `agency` row + `agency_owner` user in one transaction
- POST /auth/login, POST /auth/refresh, POST /auth/logout
- GET /auth/me — returns user incl. role, agency_id, client_business_id
- GET /auth/google/login, GET /auth/google/callback — **login-only** OAuth (distinct from Module 3's GBP OAuth)

**Pages:** /login, /register, /profile

---

### Module 2: Agency & Client Management

**Description:** Agencies (tenants) manage their own staff and the client businesses they run Google Business Profiles for. All data is scoped by `agency_id`; every service function must filter by the current user's agency.

**Models:**
```
Agency:
  - id, name, slug (unique), owner_user_id (FK -> users)
  - plan: String, default "free"  # future billing extension point, no billing logic yet
  - logo_url, website, phone, is_active
  - created_at, updated_at

ClientBusiness:
  - id, agency_id (FK -> agencies, indexed)
  - name, industry_hint, website_url, phone
  - address_line1, address_line2, city, state, postal_code, country
  - status: Enum(onboarding, active, paused, churned), default "onboarding"
  - reply_tone: String, default "friendly"  # used by future AI review responder
  - created_by_user_id (FK -> users)
  - created_at, updated_at
  # index (agency_id, status)
```

**Endpoints:**
```
GET    /agencies/{id}                      - Get own agency
PUT    /agencies/{id}                      - Update agency profile/settings
DELETE /agencies/{id}                      - Soft-delete agency (agency_owner only)
GET    /agencies                           - List all agencies (platform_admin only)
GET    /agencies/{id}/users                - List agency staff
POST   /agencies/{id}/users/invite         - Invite staff member by email
PUT    /agencies/{id}/users/{user_id}/role - Change staff sub-role
DELETE /agencies/{id}/users/{user_id}      - Remove staff, revoke their refresh tokens

GET    /clients                            - List agency's client businesses
POST   /clients                            - Create client business
GET    /clients/{id}                       - Get one (agency roles: assigned; client_owner: own only)
PUT    /clients/{id}                       - Update
DELETE /clients/{id}                       - Soft delete
```

**Pages:**
```
/agency/settings        - Agency profile/settings
/agency/staff           - Staff list + invite form
/clients                - Client business list
/clients/new            - Create client business
/clients/{id}           - Client detail
/clients/{id}/edit      - Edit client business
```

---

### Module 3: GBP OAuth + Sync

**Description:** A SEPARATE Google OAuth flow (distinct from Module 1's login OAuth) scoped to Google Business Profile API access (`business.manage` scope). Discovers and links each client's GBP location(s), then pulls profile data on demand or on a schedule. Two access-grant paths are supported: the client's own Google account consents directly (`client_oauth`), or the agency's Google account was added as a GBP "Manager" on the client's listing and the agency consents on GeoPin (`agency_manager_invite`).

**Models:**
```
GbpLocation:
  - id, client_business_id (FK -> client_businesses, indexed)
  - google_location_id, google_account_id, place_id (nullable)
  - business_name, primary_category, additional_categories (JSON list[str])
  - verification_status: Enum(unverified, pending, verified, suspended)
  - is_primary: Boolean, default True
  - sync_status: Enum(not_connected, connected, syncing, error)
  - last_synced_at (nullable)
  - created_at, updated_at
  # unique (client_business_id, google_location_id)

GbpOAuthToken:
  - id, client_business_id (FK -> client_businesses, indexed)
  - connected_by_user_id (FK -> users)
  - provider: String, default "google"
  - access_token_encrypted, refresh_token_encrypted (Fernet, TOKEN_ENCRYPTION_KEY — separate key from JWT SECRET_KEY)
  - token_expiry, scopes
  - granted_via: Enum(client_oauth, agency_manager_invite)
  - is_active: Boolean, default True
  - created_at, updated_at
```

**Endpoints:**
```
GET    /gbp/locations?client_id={id}       - List locations for a client
GET    /gbp/locations/{id}                 - Location detail
PUT    /gbp/locations/{id}                 - Update local metadata
POST   /gbp/locations/{id}/sync            - Trigger manual sync from Google
GET    /gbp/oauth/connect?client_business_id={id} - Return Google consent URL (GBP scopes)
GET    /gbp/oauth/callback                 - Exchange code, store encrypted tokens, discover + upsert locations
DELETE /gbp/oauth/{token_id}               - Disconnect / revoke GBP token
```

**Pages:**
```
/clients/{id}/gbp             - GBP connection status + location list for a client
/clients/{id}/gbp/connect     - "Connect Google Business Profile" flow entry point
/gbp/oauth/callback           - OAuth callback landing page (handles redirect from Google)
```

---

### Module 4: Onboarding Flow + Client Portal

**Description:** Agencies invite a client's business owner via a tokenized, expiring link so the client can self-register into a limited client-portal account. The onboarding wizard collects basic business info as a precursor to the (future) AI onboarding assistant. Client-portal users see a read-only/limited-approve view of their own business only.

**Models:**
```
OnboardingInvite:
  - id, client_business_id (FK -> client_businesses, indexed), agency_id (FK -> agencies, indexed)
  - token: String, unique, indexed (secrets.token_urlsafe)
  - email
  - status: Enum(pending, opened, completed, expired)
  - expires_at (default now + 7 days)
  - created_by_user_id (FK -> users)
  - completed_at (nullable)
  - created_at, updated_at
```

**Endpoints:**
```
POST   /onboarding/invites                    - Create tokenized client invite
GET    /onboarding/invites?client_id={id}     - List invites for a client
GET    /onboarding/invites/{token}            - Validate invite (public landing page)
POST   /onboarding/invites/{token}/accept     - Client sets password, creates client_owner user
POST   /onboarding/{client_id}/start          - Kick off onboarding wizard (basic info capture)
```

**Pages:**
```
/onboarding/invite/{token}         - Public invite landing/accept page
/clients/{id}/onboarding           - Onboarding wizard (agency view)
/portal                            - Client portal dashboard (role-aware, client_owner only)
/portal/profile                    - Client's own business profile status (read-only)
```

---

### Module 5: Dashboard

**Pages:** /dashboard (role-aware: agency staff see client list + GBP sync/verification status summary; client_owner redirected to /portal), /settings

---

## MVP SCOPE

Must Have:
- [x] User registration/login (agency self-signup)
- [x] Multi-tenant role model (platform_admin, agency_owner, agency_admin, agency_agent, client_owner) with strict agency_id/client_business_id row-level scoping
- [x] Agency staff invite + management
- [x] Client business CRUD
- [x] Separate GBP OAuth flow (distinct from login OAuth) with encrypted token storage
- [x] GBP location discovery + manual sync
- [x] Tokenized client onboarding invite + accept flow
- [x] Client portal (read-only profile status view, scoped to own business)
- [x] Role-aware dashboard shell + routing on frontend

Explicitly Out of Scope for this PRP (future PRP, per plan M4-M6):
- AI onboarding assistant, AI review responder, AI profile audit
- Reviews/review-replies module
- Notifications module
- Stripe billing (only `agencies.plan` column placeholder exists)
- Celery/Redis background jobs (APScheduler + FastAPI BackgroundTasks only, per deployment plan)

---

## ACCEPTANCE CRITERIA

- [ ] An agency can self-register and the owner can log in
- [ ] Agency owner/admin can invite staff and assign roles (agency_owner, agency_admin, agency_agent)
- [ ] Agency staff can CRUD client businesses, scoped strictly to their own agency (no cross-tenant access even with a guessed ID)
- [ ] Agency staff can initiate GBP OAuth for a client business and see discovered locations after callback
- [ ] GBP OAuth tokens are encrypted at rest using a key separate from the JWT signing key
- [ ] Agency staff can trigger a manual GBP sync and see `last_synced_at`/`sync_status` update
- [ ] Agency staff can generate a tokenized onboarding invite; the client can open the link, set a password, and log into a client-portal account scoped only to their own business
- [ ] Client-portal users can view (but not edit) their business's GBP connection/verification status
- [ ] 80%+ test coverage
- [ ] Docker builds successfully (docker-compose: db, backend, frontend)

---

## RUN

```bash
/generate-prp INITIAL.md
/execute-prp PRPs/[name]-prp.md
```
