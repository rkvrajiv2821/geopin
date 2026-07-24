"""Tests for POST /auth/register, /login, /me, /refresh, /logout."""

from app.models.agency import Agency
from app.models.user import User, UserRole


def test_register_creates_agency_and_owner(client, db):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "agency_name": "New Agency Co",
            "email": "founder@new-agency.com",
            "password": "supersecret1",
            "full_name": "Founder Person",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"

    user = db.query(User).filter(User.email == "founder@new-agency.com").first()
    assert user is not None
    assert user.role == UserRole.agency_owner
    assert user.agency_id is not None

    agency = db.query(Agency).filter(Agency.id == user.agency_id).first()
    assert agency is not None
    assert agency.name == "New Agency Co"
    assert agency.owner_user_id == user.id

    # The returned access token should work against /auth/me.
    me_resp = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "founder@new-agency.com"


def test_register_duplicate_email_returns_409(client):
    payload = {
        "agency_name": "Dup Agency",
        "email": "dup@dup-agency.com",
        "password": "supersecret1",
        "full_name": "Dup Person",
    }
    first = client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409
    body = second.json()
    assert body["code"] == "CONFLICT"


def test_login_success(client, test_agency_owner):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": test_agency_owner.email, "password": "password123"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body


def test_login_wrong_password(client, test_agency_owner):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": test_agency_owner.email, "password": "wrong-password"},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "INVALID_CREDENTIALS"


def test_login_nonexistent_email(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@nowhere-agency.com", "password": "whatever123"},
    )
    assert resp.status_code == 401


def test_login_inactive_account_rejected(client, db, test_agency_owner):
    test_agency_owner.is_active = False
    db.commit()

    resp = client.post(
        "/api/v1/auth/login",
        json={"email": test_agency_owner.email, "password": "password123"},
    )
    assert resp.status_code == 401


def test_me_requires_auth(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_returns_correct_user(client, auth_headers, test_agency_owner, test_client_owner):
    resp = client.get("/api/v1/auth/me", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == test_agency_owner.id
    assert body["role"] == "agency_owner"

    resp2 = client.get("/api/v1/auth/me", headers=auth_headers(test_client_owner))
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert body2["id"] == test_client_owner.id
    assert body2["role"] == "client_owner"
    assert body2["client_business_id"] == test_client_owner.client_business_id


def test_refresh_rotates_tokens(client, test_agency_owner):
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": test_agency_owner.email, "password": "password123"},
    )
    original_refresh = login_resp.json()["refresh_token"]

    refresh_resp = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": original_refresh}
    )
    assert refresh_resp.status_code == 200
    new_tokens = refresh_resp.json()
    assert new_tokens["refresh_token"] != original_refresh
    assert new_tokens["access_token"] != login_resp.json()["access_token"]

    # The old (rotated-out) refresh token must now be rejected (single-use).
    reuse_resp = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": original_refresh}
    )
    assert reuse_resp.status_code == 401

    # The newly issued refresh token should still work.
    second_refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": new_tokens["refresh_token"]}
    )
    assert second_refresh.status_code == 200


def test_refresh_with_garbage_token_fails(client):
    resp = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-real-token"})
    assert resp.status_code == 401


def test_logout_revokes_refresh_token(client, test_agency_owner):
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": test_agency_owner.email, "password": "password123"},
    )
    refresh_token = login_resp.json()["refresh_token"]

    logout_resp = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    assert logout_resp.status_code == 204

    reuse_resp = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert reuse_resp.status_code == 401


def test_logout_is_idempotent_for_unknown_token(client):
    resp = client.post("/api/v1/auth/logout", json={"refresh_token": "never-issued"})
    assert resp.status_code == 204
