"""Shared pytest fixtures for the backend test suite.

Follows the pattern demonstrated in skills/TESTING.md (test_db fixture using
create_all/drop_all around each test, a `client` fixture with `get_db`
overridden, a `test_user`-style fixture, and an `auth_headers` fixture that
mints a real JWT). The skill's example points at a local Postgres test
database; this suite instead uses an in-memory SQLite database (the skill's
documented fallback for speed) since no Postgres instance is available in
this environment. SQLite is wired up with StaticPool so the single in-memory
connection is shared across every session created during a test, which is
required for SQLite's `:memory:` mode to behave like a real shared database
under FastAPI's dependency-injected sessions.

IMPORTANT: the environment variables below MUST be set before any `app.*`
module is imported, because `app.config.Settings` reads `DATABASE_URL` /
`SECRET_KEY` at import time and has no defaults for either.
"""

import os
import sys
from pathlib import Path

# Ensure `backend/` (the parent of this `tests` package) is on sys.path so
# `import app...` resolves no matter which directory pytest is invoked from.
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cryptography.fernet import Fernet  # noqa: E402

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-do-not-use-in-prod")
os.environ.setdefault("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
os.environ.setdefault("FRONTEND_URL", "http://localhost:3000")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.auth.jwt import create_access_token, hash_password  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.agency import Agency  # noqa: E402
from app.models.client_business import ClientBusiness, ClientBusinessStatus  # noqa: E402
from app.models.gbp_location import (  # noqa: E402
    GbpLocation,
    GbpSyncStatus,
    GbpVerificationStatus,
)
from app.models.user import User, UserRole  # noqa: E402

TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)


@pytest.fixture
def db():
    """Fresh schema for every test (create_all / drop_all around each test,
    per skills/TESTING.md)."""
    Base.metadata.create_all(bind=engine)
    session = TestSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db):
    """FastAPI TestClient with `get_db` overridden to yield the test
    session, so every request in a test shares the same DB state."""
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers():
    """Factory fixture: auth_headers(user) -> {"Authorization": "Bearer ..."}

    Mints a real access token via app.auth.jwt.create_access_token so
    requests exercise the exact same decode path as production.
    """

    def _make(user: User) -> dict[str, str]:
        token = create_access_token(user.id)
        return {"Authorization": f"Bearer {token}"}

    return _make


# ---------------------------------------------------------------------------
# Tenant A: the "home" agency for most tests
# ---------------------------------------------------------------------------
@pytest.fixture
def test_agency(db) -> Agency:
    agency = Agency(name="Acme Agency", slug="acme-agency")
    db.add(agency)
    db.commit()
    db.refresh(agency)
    return agency


@pytest.fixture
def test_agency_owner(db, test_agency) -> User:
    user = User(
        email="owner@acme-agency.com",
        hashed_password=hash_password("password123"),
        full_name="Acme Owner",
        role=UserRole.agency_owner,
        agency_id=test_agency.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    test_agency.owner_user_id = user.id
    db.commit()
    return user


@pytest.fixture
def test_client_business(db, test_agency, test_agency_owner) -> ClientBusiness:
    client_business = ClientBusiness(
        agency_id=test_agency.id,
        name="Joe's Pizza",
        status=ClientBusinessStatus.active,
        created_by_user_id=test_agency_owner.id,
    )
    db.add(client_business)
    db.commit()
    db.refresh(client_business)
    return client_business


@pytest.fixture
def test_client_owner(db, test_client_business) -> User:
    user = User(
        email="client@joespizza-client.com",
        hashed_password=hash_password("password123"),
        full_name="Joe Client",
        role=UserRole.client_owner,
        client_business_id=test_client_business.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Tenant B: a second, unrelated agency — used for cross-tenant isolation tests
# ---------------------------------------------------------------------------
@pytest.fixture
def test_agency_b(db) -> Agency:
    agency = Agency(name="Beta Agency", slug="beta-agency")
    db.add(agency)
    db.commit()
    db.refresh(agency)
    return agency


@pytest.fixture
def test_agency_b_owner(db, test_agency_b) -> User:
    user = User(
        email="owner@beta-agency.com",
        hashed_password=hash_password("password123"),
        full_name="Beta Owner",
        role=UserRole.agency_owner,
        agency_id=test_agency_b.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    test_agency_b.owner_user_id = user.id
    db.commit()
    return user


@pytest.fixture
def test_client_business_b(db, test_agency_b, test_agency_b_owner) -> ClientBusiness:
    client_business = ClientBusiness(
        agency_id=test_agency_b.id,
        name="Beta Biz",
        status=ClientBusinessStatus.active,
        created_by_user_id=test_agency_b_owner.id,
    )
    db.add(client_business)
    db.commit()
    db.refresh(client_business)
    return client_business


# ---------------------------------------------------------------------------
# Additional roles on tenant A — used by AI-module tests (M4-M6) for
# role-restriction assertions (e.g. agency_agent excluded from an endpoint
# platform_admin/agency_owner/agency_admin may reach).
# ---------------------------------------------------------------------------
@pytest.fixture
def test_agency_agent(db, test_agency) -> User:
    user = User(
        email="agent@acme-agency.com",
        hashed_password=hash_password("password123"),
        full_name="Acme Agent",
        role=UserRole.agency_agent,
        agency_id=test_agency.id,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_platform_admin(db) -> User:
    user = User(
        email="admin@geopin.com",
        hashed_password=hash_password("password123"),
        full_name="Platform Admin",
        role=UserRole.platform_admin,
        agency_id=None,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# GbpLocation fixtures — Review/AuditReport/ReviewReply/AiOnboardingDraft all
# hang off gbp_location_id or client_business_id, so most M4-M6 tests need at
# least one connected, "complete" location to work with.
# ---------------------------------------------------------------------------
@pytest.fixture
def test_gbp_location(db, test_client_business) -> GbpLocation:
    location = GbpLocation(
        client_business_id=test_client_business.id,
        google_location_id="locations/1",
        google_account_id="accounts/1",
        business_name="Joe's Pizza - Main St",
        primary_category="Pizza Restaurant",
        additional_categories=["Italian Restaurant", "Restaurant"],
        verification_status=GbpVerificationStatus.verified,
        is_primary=True,
        sync_status=GbpSyncStatus.connected,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


@pytest.fixture
def test_gbp_location_b(db, test_client_business_b) -> GbpLocation:
    location = GbpLocation(
        client_business_id=test_client_business_b.id,
        google_location_id="locations/2",
        google_account_id="accounts/2",
        business_name="Beta Biz - Main St",
        primary_category="Cafe",
        additional_categories=["Coffee Shop"],
        verification_status=GbpVerificationStatus.verified,
        is_primary=True,
        sync_status=GbpSyncStatus.connected,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return location
