"""Tests for /clients CRUD + tenant isolation.

Tenant isolation (assert_client_business_access, via
app/auth/dependencies.py) is the single most important behavior in this
module: an agency A user must never be able to read or mutate agency B's
client_business, whether via the list endpoint, a direct GET by id, or a
mutation (PUT/DELETE) by id.
"""


def test_create_client_as_agency_owner(client, auth_headers, test_agency, test_agency_owner):
    resp = client.post(
        "/api/v1/clients",
        json={"name": "Fresh Cuts Barbershop", "industry_hint": "barbershop"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Fresh Cuts Barbershop"
    assert body["agency_id"] == test_agency.id
    assert body["status"] == "onboarding"


def test_get_client_as_agency_owner(client, auth_headers, test_agency_owner, test_client_business):
    resp = client.get(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == test_client_business.id


def test_update_client_as_agency_owner(client, auth_headers, test_agency_owner, test_client_business):
    resp = client.put(
        f"/api/v1/clients/{test_client_business.id}",
        json={"name": "Joe's Pizza & Pasta"},
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Joe's Pizza & Pasta"


def test_delete_client_as_agency_owner(client, auth_headers, test_agency_owner, test_client_business):
    resp = client.delete(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 204

    # Soft-deleted: no longer retrievable.
    get_resp = client.get(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_agency_owner)
    )
    assert get_resp.status_code == 404


# ---------------------------------------------------------------------------
# Tenant isolation — the critical tests
# ---------------------------------------------------------------------------
def test_list_clients_does_not_leak_other_agencys_clients(
    client, auth_headers, test_agency_b_owner, test_client_business, test_client_business_b
):
    """Agency B's user listing clients must see only agency B's clients,
    never agency A's `test_client_business`."""
    resp = client.get("/api/v1/clients", headers=auth_headers(test_agency_b_owner))
    assert resp.status_code == 200
    ids = [c["id"] for c in resp.json()]
    assert test_client_business_b.id in ids
    assert test_client_business.id not in ids


def test_get_client_by_id_cross_tenant_is_forbidden_not_leaked(
    client, auth_headers, test_agency_b_owner, test_client_business
):
    """Agency B's user directly GETs agency A's client by id — must get a
    403 (tenant mismatch), never a 200 with agency A's data, and never a 404
    that would let an attacker distinguish "doesn't exist" from "exists but
    isn't mine" in a way that leaks existence... here the contract is
    explicit 403."""
    resp = client.get(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403
    body = resp.json()
    assert body["code"] == "TENANT_MISMATCH"
    # Must not leak the other tenant's data in the error body.
    assert "Joe's Pizza" not in resp.text


def test_update_client_cross_tenant_is_forbidden(
    client, auth_headers, test_agency_b_owner, test_client_business
):
    resp = client.put(
        f"/api/v1/clients/{test_client_business.id}",
        json={"name": "Hijacked Name"},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_delete_client_cross_tenant_is_forbidden(
    client, auth_headers, test_agency_b_owner, test_client_business
):
    resp = client.delete(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# client_owner role: view-only
# ---------------------------------------------------------------------------
def test_client_owner_can_view_own_client(client, auth_headers, test_client_owner, test_client_business):
    resp = client.get(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_client_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == test_client_business.id


def test_client_owner_list_only_sees_own_client(
    client, auth_headers, test_client_owner, test_client_business, test_client_business_b
):
    resp = client.get("/api/v1/clients", headers=auth_headers(test_client_owner))
    assert resp.status_code == 200
    ids = [c["id"] for c in resp.json()]
    assert ids == [test_client_business.id]


def test_client_owner_cannot_create_client(client, auth_headers, test_client_owner):
    resp = client.post(
        "/api/v1/clients",
        json={"name": "Should Not Be Created"},
        headers=auth_headers(test_client_owner),
    )
    assert resp.status_code == 403


def test_client_owner_cannot_update_client(
    client, auth_headers, test_client_owner, test_client_business
):
    resp = client.put(
        f"/api/v1/clients/{test_client_business.id}",
        json={"name": "Should Not Update"},
        headers=auth_headers(test_client_owner),
    )
    assert resp.status_code == 403


def test_client_owner_cannot_delete_client(
    client, auth_headers, test_client_owner, test_client_business
):
    resp = client.delete(
        f"/api/v1/clients/{test_client_business.id}", headers=auth_headers(test_client_owner)
    )
    assert resp.status_code == 403


def test_client_owner_cannot_view_other_clients_business(
    client, auth_headers, test_client_owner, test_client_business_b
):
    resp = client.get(
        f"/api/v1/clients/{test_client_business_b.id}", headers=auth_headers(test_client_owner)
    )
    assert resp.status_code == 403


def test_get_nonexistent_client_returns_404(client, auth_headers, test_agency_owner):
    resp = client.get("/api/v1/clients/999999", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 404
