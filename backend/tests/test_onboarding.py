"""Tests for the client-onboarding invite flow: create (agency-side),
validate + accept (public), and the resulting client_owner login."""

from datetime import datetime, timedelta, timezone

from app.models.onboarding_invite import OnboardingInvite, OnboardingInviteStatus
from app.models.user import User


def _invite_token_for(db, invite_id: int) -> str:
    invite = db.query(OnboardingInvite).filter(OnboardingInvite.id == invite_id).first()
    return invite.token


def test_create_invite_by_agency_owner(
    client, auth_headers, test_agency_owner, test_client_business
):
    resp = client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "newclient@joespizza-client.com"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "newclient@joespizza-client.com"
    assert body["status"] == "pending"
    assert body["client_business_id"] == test_client_business.id


def test_create_invite_cross_tenant_forbidden(
    client, auth_headers, test_agency_b_owner, test_client_business
):
    resp = client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "sneaky@joespizza-client.com"},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_validate_invite_public_and_flips_to_opened(
    client, db, auth_headers, test_agency_owner, test_client_business
):
    create_resp = client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "invitee@joespizza-client.com"},
        headers=auth_headers(test_agency_owner),
    )
    token = _invite_token_for(db, create_resp.json()["id"])

    validate_resp = client.get(f"/api/v1/onboarding/invites/{token}")
    assert validate_resp.status_code == 200
    body = validate_resp.json()
    assert body["valid"] is True
    assert body["client_business_name"] == test_client_business.name
    assert body["email"] == "invitee@joespizza-client.com"

    invite = db.query(OnboardingInvite).filter(OnboardingInvite.token == token).first()
    assert invite.status == OnboardingInviteStatus.opened


def test_validate_invite_not_found(client):
    resp = client.get("/api/v1/onboarding/invites/this-token-does-not-exist")
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is False
    assert body["status"] == "not_found"


def test_accept_invite_creates_client_owner_and_logs_in(
    client, db, auth_headers, test_agency_owner, test_client_business
):
    create_resp = client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "acceptme@joespizza-client.com"},
        headers=auth_headers(test_agency_owner),
    )
    token = _invite_token_for(db, create_resp.json()["id"])

    accept_resp = client.post(
        f"/api/v1/onboarding/invites/{token}/accept",
        json={"password": "brandnewpass1", "full_name": "Accepted Client"},
    )
    assert accept_resp.status_code == 200
    tokens = accept_resp.json()
    assert "access_token" in tokens

    new_user = db.query(User).filter(User.email == "acceptme@joespizza-client.com").first()
    assert new_user is not None
    assert new_user.role.value == "client_owner"
    assert new_user.client_business_id == test_client_business.id
    assert new_user.agency_id is None

    invite = db.query(OnboardingInvite).filter(OnboardingInvite.token == token).first()
    assert invite.status == OnboardingInviteStatus.completed
    assert invite.completed_at is not None

    # New user can log in independently and /auth/me is scoped correctly.
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "acceptme@joespizza-client.com", "password": "brandnewpass1"},
    )
    assert login_resp.status_code == 200
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_resp.json()['access_token']}"},
    )
    assert me_resp.status_code == 200
    me_body = me_resp.json()
    assert me_body["role"] == "client_owner"
    assert me_body["client_business_id"] == test_client_business.id
    assert me_body["agency_id"] is None


def test_accept_expired_invite_fails_cleanly(client, db, test_client_business, test_agency):
    expired_invite = OnboardingInvite(
        client_business_id=test_client_business.id,
        agency_id=test_agency.id,
        token="expired-token-1234567890",
        email="toolate@joespizza-client.com",
        status=OnboardingInviteStatus.pending,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    db.add(expired_invite)
    db.commit()

    resp = client.post(
        "/api/v1/onboarding/invites/expired-token-1234567890/accept",
        json={"password": "wontmatter1", "full_name": "Too Late"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "CONFLICT"

    # No user should have been created.
    assert db.query(User).filter(User.email == "toolate@joespizza-client.com").first() is None

    # The invite's status should have been auto-flipped to expired.
    db.refresh(expired_invite)
    assert expired_invite.status == OnboardingInviteStatus.expired


def test_accept_already_completed_invite_fails_cleanly(
    client, db, auth_headers, test_agency_owner, test_client_business
):
    create_resp = client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "onlyonce@joespizza-client.com"},
        headers=auth_headers(test_agency_owner),
    )
    token = _invite_token_for(db, create_resp.json()["id"])

    first = client.post(
        f"/api/v1/onboarding/invites/{token}/accept",
        json={"password": "firsttimepass1", "full_name": "First Timer"},
    )
    assert first.status_code == 200

    second = client.post(
        f"/api/v1/onboarding/invites/{token}/accept",
        json={"password": "secondtimepass1", "full_name": "Second Timer"},
    )
    assert second.status_code == 409
    assert second.json()["code"] == "CONFLICT"


def test_list_invites_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_owner, test_agency_b_owner, test_client_business
):
    client.post(
        f"/api/v1/onboarding/invites?client_business_id={test_client_business.id}",
        json={"email": "listed@joespizza-client.com"},
        headers=auth_headers(test_agency_owner),
    )

    resp = client.get(
        f"/api/v1/onboarding/invites?client_id={test_client_business.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403
