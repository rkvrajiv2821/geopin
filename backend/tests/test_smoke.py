def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_me_unauthorized(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_authorized(client, auth_headers, test_agency_owner):
    resp = client.get("/api/v1/auth/me", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    assert resp.json()["email"] == "owner@acme-agency.com"
