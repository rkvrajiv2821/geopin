"""Tests for /agencies staff management: invite permissions, role-escalation
guards, and refresh-token revocation on staff removal."""

from app.auth.jwt import hash_password
from app.models.user import User, UserRole
from app.services import auth_service


def _make_staff(db, agency, role=UserRole.agency_agent, email="agent@acme-agency.com") -> User:
    staff = User(
        email=email,
        hashed_password=hash_password("password123"),
        full_name="Staff Member",
        role=role,
        agency_id=agency.id,
        is_active=True,
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff


def test_invite_staff_as_owner_succeeds(client, auth_headers, test_agency, test_agency_owner):
    resp = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json={"email": "newhire@acme-agency.com", "full_name": "New Hire", "role": "agency_agent"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "newhire@acme-agency.com"
    assert body["role"] == "agency_agent"


def test_invite_staff_forbidden_for_agent_role(client, db, auth_headers, test_agency):
    agent = _make_staff(db, test_agency)
    resp = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json={"email": "someone@acme-agency.com", "role": "agency_agent"},
        headers=auth_headers(agent),
    )
    assert resp.status_code == 403


def test_invite_staff_rejects_escalation_to_agency_owner(
    client, auth_headers, test_agency, test_agency_owner
):
    resp = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json={"email": "wannabe-owner@acme-agency.com", "role": "agency_owner"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 422


def test_invite_staff_rejects_escalation_to_platform_admin(
    client, auth_headers, test_agency, test_agency_owner
):
    resp = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json={"email": "wannabe-admin@acme-agency.com", "role": "platform_admin"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 422


def test_update_staff_role_rejects_escalation(
    client, db, auth_headers, test_agency, test_agency_owner
):
    staff = _make_staff(db, test_agency)
    resp = client.put(
        f"/api/v1/agencies/{test_agency.id}/users/{staff.id}/role",
        json={"role": "agency_owner"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 422


def test_update_staff_role_success(client, db, auth_headers, test_agency, test_agency_owner):
    staff = _make_staff(db, test_agency)
    resp = client.put(
        f"/api/v1/agencies/{test_agency.id}/users/{staff.id}/role",
        json={"role": "agency_admin"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "agency_admin"


def test_remove_staff_revokes_refresh_tokens(
    client, db, auth_headers, test_agency, test_agency_owner
):
    staff = _make_staff(db, test_agency)
    # Simulate a previously issued refresh token for the staff member.
    raw_refresh_token = auth_service.create_refresh_token_record(db, staff.id)

    resp = client.delete(
        f"/api/v1/agencies/{test_agency.id}/users/{staff.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 204

    refresh_resp = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": raw_refresh_token}
    )
    assert refresh_resp.status_code == 401

    db.refresh(staff)
    assert staff.is_active is False


def test_remove_staff_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_agency, test_agency_owner
):
    staff = _make_staff(db, test_agency)
    resp = client.delete(
        f"/api/v1/agencies/{test_agency.id}/users/{staff.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_get_agency_as_owner(client, auth_headers, test_agency, test_agency_owner):
    resp = client.get(f"/api/v1/agencies/{test_agency.id}", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    assert resp.json()["id"] == test_agency.id


def test_get_agency_cross_tenant_forbidden(client, auth_headers, test_agency, test_agency_b_owner):
    resp = client.get(
        f"/api/v1/agencies/{test_agency.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_update_agency_as_owner(client, auth_headers, test_agency, test_agency_owner):
    resp = client.put(
        f"/api/v1/agencies/{test_agency.id}",
        json={"website": "https://acme-agency.example"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["website"] == "https://acme-agency.example"


def test_update_agency_cross_tenant_forbidden(
    client, auth_headers, test_agency, test_agency_b_owner
):
    resp = client.put(
        f"/api/v1/agencies/{test_agency.id}",
        json={"website": "https://hijacked.example"},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_delete_agency_as_owner_deactivates(client, db, auth_headers, test_agency, test_agency_owner):
    resp = client.delete(f"/api/v1/agencies/{test_agency.id}", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 204
    db.refresh(test_agency)
    assert test_agency.is_active is False


def test_delete_agency_forbidden_for_admin_role(client, db, auth_headers, test_agency):
    admin = _make_staff(db, test_agency, role=UserRole.agency_admin, email="admin@acme-agency.com")
    resp = client.delete(f"/api/v1/agencies/{test_agency.id}", headers=auth_headers(admin))
    assert resp.status_code == 403


def test_list_agency_staff(client, db, auth_headers, test_agency, test_agency_owner):
    _make_staff(db, test_agency, email="staff-a@acme-agency.com")
    resp = client.get(
        f"/api/v1/agencies/{test_agency.id}/users", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    emails = {member["email"] for member in resp.json()}
    assert "owner@acme-agency.com" in emails
    assert "staff-a@acme-agency.com" in emails


def test_list_agency_staff_cross_tenant_forbidden(client, auth_headers, test_agency, test_agency_b_owner):
    resp = client.get(
        f"/api/v1/agencies/{test_agency.id}/users", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_invite_staff_duplicate_email_conflict(client, auth_headers, test_agency, test_agency_owner):
    payload = {"email": "dupe-staff@acme-agency.com", "role": "agency_agent"}
    first = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json=payload,
        headers=auth_headers(test_agency_owner),
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/v1/agencies/{test_agency.id}/users/invite",
        json=payload,
        headers=auth_headers(test_agency_owner),
    )
    assert second.status_code == 409


def test_update_staff_role_unknown_user_404(client, auth_headers, test_agency, test_agency_owner):
    resp = client.put(
        f"/api/v1/agencies/{test_agency.id}/users/999999/role",
        json={"role": "agency_admin"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 404


def test_remove_staff_unknown_user_404(client, auth_headers, test_agency, test_agency_owner):
    resp = client.delete(
        f"/api/v1/agencies/{test_agency.id}/users/999999",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 404
