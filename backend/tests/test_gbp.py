"""Tests for the GBP module: tenant isolation on /gbp/locations, and OAuth
token encryption/round-trip. External Google calls are never made directly —
`app.integrations.google_business.list_accessible_locations` and friends are
monkeypatched wherever a service function would otherwise reach out over
httpx to a real Google endpoint.
"""

import asyncio

import pytest

from app.exceptions import AppException
from app.models.gbp_location import GbpLocation, GbpSyncStatus, GbpVerificationStatus
from app.services import gbp_oauth_service, gbp_sync


def _make_location(db, client_business, google_location_id="locations/1") -> GbpLocation:
    location = GbpLocation(
        client_business_id=client_business.id,
        google_location_id=google_location_id,
        business_name="Joe's Pizza - Main St",
        sync_status=GbpSyncStatus.connected,
    )
    db.add(location)
    db.commit()
    db.refresh(location)
    return location


# ---------------------------------------------------------------------------
# Tenant isolation on GET /gbp/locations
# ---------------------------------------------------------------------------
def test_list_locations_agency_owner_can_view_own(
    client, db, auth_headers, test_agency_owner, test_client_business
):
    _make_location(db, test_client_business)

    resp = client.get(
        f"/api/v1/gbp/locations?client_id={test_client_business.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["business_name"] == "Joe's Pizza - Main St"


def test_list_locations_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_client_business
):
    _make_location(db, test_client_business)

    resp = client.get(
        f"/api/v1/gbp/locations?client_id={test_client_business.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403
    assert "Joe's Pizza" not in resp.text


def test_list_locations_client_owner_can_view_own(
    client, db, auth_headers, test_client_owner, test_client_business
):
    _make_location(db, test_client_business)

    resp = client.get(
        f"/api/v1/gbp/locations?client_id={test_client_business.id}",
        headers=auth_headers(test_client_owner),
    )
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_list_locations_client_owner_cannot_view_other_business(
    client, db, auth_headers, test_client_owner, test_client_business_b
):
    _make_location(db, test_client_business_b)

    resp = client.get(
        f"/api/v1/gbp/locations?client_id={test_client_business_b.id}",
        headers=auth_headers(test_client_owner),
    )
    assert resp.status_code == 403


def test_get_location_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_client_business
):
    location = _make_location(db, test_client_business)

    resp = client.get(
        f"/api/v1/gbp/locations/{location.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_update_location_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_client_business
):
    location = _make_location(db, test_client_business)

    resp = client.put(
        f"/api/v1/gbp/locations/{location.id}",
        json={"business_name": "Hijacked"},
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Token encryption round-trip
# ---------------------------------------------------------------------------
def test_encrypt_decrypt_token_roundtrip():
    plaintext = "ya29.fake-google-access-token-value"
    encrypted = gbp_oauth_service.encrypt_token(plaintext)
    assert encrypted != plaintext
    assert gbp_oauth_service.decrypt_token(encrypted) == plaintext


def test_decrypt_tampered_token_raises():
    encrypted = gbp_oauth_service.encrypt_token("some-token")
    tampered = encrypted[:-4] + "abcd"
    with pytest.raises(AppException):
        gbp_oauth_service.decrypt_token(tampered)


def test_store_tokens_persists_encrypted_and_deactivates_previous(db, test_client_business):
    first = gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT1", "refresh_token": "RT1", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )
    assert first.access_token_encrypted != "AT1"
    assert gbp_oauth_service.decrypt_token(first.access_token_encrypted) == "AT1"
    assert first.is_active is True

    second = gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT2", "refresh_token": "RT2", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )
    db.refresh(first)
    assert first.is_active is False
    assert second.is_active is True


def test_store_tokens_missing_refresh_token_raises(db, test_client_business):
    with pytest.raises(AppException):
        gbp_oauth_service.store_tokens(
            db,
            client_business_id=test_client_business.id,
            connected_by_user_id=None,
            token_data={"access_token": "AT_ONLY", "expires_in": 3600},
            granted_via="client_oauth",
        )


def test_revoke_token_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_client_business
):
    token = gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )
    resp = client.delete(
        f"/api/v1/gbp/oauth/{token.id}", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_revoke_token_by_owner_succeeds(
    client, db, auth_headers, test_agency_owner, test_client_business
):
    token = gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )
    resp = client.delete(
        f"/api/v1/gbp/oauth/{token.id}", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 204
    db.refresh(token)
    assert token.is_active is False


# ---------------------------------------------------------------------------
# gbp_sync — external Google calls are monkeypatched, never hit the network
# ---------------------------------------------------------------------------
def test_discover_and_link_locations_creates_new_rows(monkeypatch, db, test_client_business):
    async def fake_list_accessible_locations(access_token: str) -> list[dict]:
        return [
            {
                "name": "locations/12345",
                "title": "Joe's Pizza - Main St",
                "categories": {
                    "primaryCategory": {"displayName": "Pizza Restaurant"},
                    "additionalCategories": [{"displayName": "Italian Restaurant"}],
                },
                "metadata": {"hasVoiceOfMerchant": True},
                "_google_account_id": "accounts/999",
            }
        ]

    monkeypatch.setattr(gbp_sync, "list_accessible_locations", fake_list_accessible_locations)

    linked = asyncio.run(
        gbp_sync.discover_and_link_locations(db, test_client_business.id, "fake-access-token")
    )
    assert len(linked) == 1
    location = linked[0]
    assert location.business_name == "Joe's Pizza - Main St"
    assert location.primary_category == "Pizza Restaurant"
    assert location.additional_categories == ["Italian Restaurant"]
    assert location.verification_status == GbpVerificationStatus.verified
    assert location.sync_status == GbpSyncStatus.connected

    stored = db.query(GbpLocation).filter(GbpLocation.client_business_id == test_client_business.id).all()
    assert len(stored) == 1


def test_discover_and_link_locations_updates_existing_row(monkeypatch, db, test_client_business):
    existing = _make_location(db, test_client_business, google_location_id="locations/12345")
    existing.business_name = "Old Name"
    db.commit()

    async def fake_list_accessible_locations(access_token: str) -> list[dict]:
        return [
            {
                "name": "locations/12345",
                "title": "Renamed Location",
                "categories": {},
                "metadata": {},
                "_google_account_id": "accounts/999",
            }
        ]

    monkeypatch.setattr(gbp_sync, "list_accessible_locations", fake_list_accessible_locations)

    linked = asyncio.run(
        gbp_sync.discover_and_link_locations(db, test_client_business.id, "fake-access-token")
    )
    assert len(linked) == 1
    assert linked[0].id == existing.id
    assert linked[0].business_name == "Renamed Location"

    stored = db.query(GbpLocation).filter(GbpLocation.client_business_id == test_client_business.id).all()
    assert len(stored) == 1


def test_sync_location_marks_error_on_failure(monkeypatch, db, test_client_business):
    location = _make_location(db, test_client_business)

    gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )

    async def fake_get_location_details(access_token: str, location_resource_name: str) -> dict:
        raise RuntimeError("Google is down")

    monkeypatch.setattr(gbp_sync, "get_location_details", fake_get_location_details)

    result = asyncio.run(gbp_sync.sync_location(db, location))
    assert result.sync_status == GbpSyncStatus.error


def test_sync_location_success_updates_fields(monkeypatch, db, test_client_business):
    location = _make_location(db, test_client_business)

    gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )

    async def fake_get_location_details(access_token: str, location_resource_name: str) -> dict:
        return {
            "title": "Synced Name",
            "categories": {"primaryCategory": {"displayName": "Cafe"}},
            "metadata": {"hasVoiceOfMerchant": False},
        }

    monkeypatch.setattr(gbp_sync, "get_location_details", fake_get_location_details)

    result = asyncio.run(gbp_sync.sync_location(db, location))
    assert result.sync_status == GbpSyncStatus.connected
    assert result.business_name == "Synced Name"
    assert result.verification_status == GbpVerificationStatus.unverified


def test_get_valid_access_token_returns_cached_when_not_expiring(db, test_client_business):
    token = gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT_CACHED", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )
    result = asyncio.run(gbp_oauth_service.get_valid_access_token(db, test_client_business.id))
    assert result == "AT_CACHED"
    assert token.access_token_encrypted != "AT_CACHED"


def test_get_valid_access_token_no_connection_raises(db, test_client_business):
    with pytest.raises(AppException):
        asyncio.run(gbp_oauth_service.get_valid_access_token(db, test_client_business.id))


# ---------------------------------------------------------------------------
# OAuth connect / sync endpoints (router-level, external calls monkeypatched)
# ---------------------------------------------------------------------------
def test_oauth_connect_returns_authorization_url(
    client, auth_headers, test_agency_owner, test_client_business
):
    resp = client.get(
        f"/api/v1/gbp/oauth/connect?client_business_id={test_client_business.id}",
        headers=auth_headers(test_agency_owner),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "authorization_url" in body
    assert body["authorization_url"].startswith("https://accounts.google.com/")
    assert f"state={test_client_business.id}" in body["authorization_url"]


def test_oauth_connect_cross_tenant_forbidden(
    client, auth_headers, test_agency_b_owner, test_client_business
):
    resp = client.get(
        f"/api/v1/gbp/oauth/connect?client_business_id={test_client_business.id}",
        headers=auth_headers(test_agency_b_owner),
    )
    assert resp.status_code == 403


def test_sync_location_endpoint_updates_via_service(
    client, db, monkeypatch, auth_headers, test_agency_owner, test_client_business
):
    location = _make_location(db, test_client_business)
    gbp_oauth_service.store_tokens(
        db,
        client_business_id=test_client_business.id,
        connected_by_user_id=None,
        token_data={"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"},
        granted_via="client_oauth",
    )

    async def fake_get_location_details(access_token: str, location_resource_name: str) -> dict:
        return {"title": "Endpoint Synced", "categories": {}, "metadata": {}}

    monkeypatch.setattr(gbp_sync, "get_location_details", fake_get_location_details)

    resp = client.post(
        f"/api/v1/gbp/locations/{location.id}/sync", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["business_name"] == "Endpoint Synced"


def test_sync_location_endpoint_cross_tenant_forbidden(
    client, db, auth_headers, test_agency_b_owner, test_client_business
):
    location = _make_location(db, test_client_business)
    resp = client.post(
        f"/api/v1/gbp/locations/{location.id}/sync", headers=auth_headers(test_agency_b_owner)
    )
    assert resp.status_code == 403


def test_oauth_callback_success_redirects_to_frontend(client, db, monkeypatch, test_client_business):
    import app.routers.gbp as gbp_router

    async def fake_exchange_gbp_code(code: str) -> dict:
        return {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600, "scope": "biz"}

    async def fake_discover_and_link_locations(db, client_business_id, access_token):
        return []

    monkeypatch.setattr(gbp_router, "exchange_gbp_code", fake_exchange_gbp_code)
    monkeypatch.setattr(gbp_router.gbp_sync, "discover_and_link_locations", fake_discover_and_link_locations)

    state = f"{test_client_business.id}:nonce123"
    resp = client.get(
        f"/api/v1/gbp/oauth/callback?code=fake-code&state={state}", follow_redirects=False
    )
    assert resp.status_code in (302, 307)
    assert f"/clients/{test_client_business.id}/gbp?connected=true" in resp.headers["location"]

    token = db.query(GbpLocation).filter(GbpLocation.client_business_id == test_client_business.id).all()
    assert token == []  # no locations were discovered in this fake, that's fine


def test_oauth_callback_malformed_state_returns_400(client):
    resp = client.get("/api/v1/gbp/oauth/callback?code=abc&state=not-a-valid-state")
    assert resp.status_code == 400
