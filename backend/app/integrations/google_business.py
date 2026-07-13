"""Thin httpx wrapper around the Google Business Profile APIs.

ASSUMPTION / UNVERIFIED EXTERNAL API SHAPE (flag for later validation):
Google splits "Business Profile" management across several REST APIs
(Account Management API, Business Information API, etc.), and the exact
endpoint paths/response shapes below are implemented from best knowledge of
the *Business Information API* (`mybusinessbusinessinformation.googleapis.com`,
version `v1`), not verified against a live call with real credentials. In
particular:

  - `list_accessible_locations` assumes the caller already knows the
    Google "account" resource — in the real API you typically must first
    call the separate Account Management API
    (`mybusinessaccountmanagement.googleapis.com/v1/accounts`) to enumerate
    the accounts a user has access to, THEN list locations per account via
    `GET https://mybusinessbusinessinformation.googleapis.com/v1/accounts/{accountId}/locations`.
    Since this MVP only needs "every location this OAuth grant can see," this
    module folds both steps together: it first resolves accessible accounts,
    then fans out to list locations per account. **This two-step shape
    should be validated against Google's current API docs before going live**
    — Google has churned this API surface (My Business API v4 -> the split
    Business Information/Account Management/Performance APIs) multiple
    times.
  - `get_location_details` assumes
    `GET https://mybusinessbusinessinformation.googleapis.com/v1/{location_resource_name}`
    with a `readMask` query param selecting the fields we care about,
    matching the documented `locations.get` shape.
  - Response field names (`title`, `categories.primaryCategory`,
    `metadata.duplicateLocation`, etc.) are inferred from Google's
    documented Location resource schema and may need adjustment.

Keep these functions narrow and typed — this is not a full GBP SDK, just
what discovery + sync need.
"""

import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# The Account Management API lives on a different host than
# settings.GBP_API_BASE_URL (which points at the Business Information API).
# Both are part of the same overall "Business Profile" product surface.
_ACCOUNTS_API_BASE_URL = "https://mybusinessaccountmanagement.googleapis.com/v1"

_LOCATION_READ_MASK = (
    "name,title,phoneNumbers,categories,storefrontAddress,"
    "websiteUri,regularHours,metadata,storeCode"
)


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


async def _list_accessible_accounts(client: httpx.AsyncClient, access_token: str) -> list[dict]:
    """List the Google "accounts" (businesses/organizations) this OAuth
    grant can act on. See module docstring — this is an assumption about
    the real Account Management API shape."""
    response = await client.get(
        f"{_ACCOUNTS_API_BASE_URL}/accounts",
        headers=_auth_headers(access_token),
    )
    response.raise_for_status()
    return response.json().get("accounts", [])


async def list_accessible_locations(access_token: str) -> list[dict]:
    """Return every GBP location visible to this OAuth grant, across all
    accounts the grant has access to.

    Each dict is a raw Google "Location" resource (see module docstring for
    the assumed field shape). Callers (gbp_sync.discover_and_link_locations)
    are responsible for mapping these onto `GbpLocation` rows.
    """
    locations: list[dict] = []
    async with httpx.AsyncClient(timeout=15.0, base_url=settings.GBP_API_BASE_URL) as client:
        accounts = await _list_accessible_accounts(client, access_token)

        for account in accounts:
            account_name = account.get("name")  # e.g. "accounts/1234567890"
            if not account_name:
                continue

            response = await client.get(
                f"/{account_name}/locations",
                headers=_auth_headers(access_token),
                params={"readMask": _LOCATION_READ_MASK},
            )
            response.raise_for_status()
            payload = response.json()

            for location in payload.get("locations", []):
                # Carry the owning account id through so the caller can
                # persist it on GbpLocation.google_account_id.
                location["_google_account_id"] = account_name
                locations.append(location)

    return locations


async def get_location_details(access_token: str, location_resource_name: str) -> dict:
    """Fetch full detail (categories, hours, verification state) for a
    single location.

    `location_resource_name` is the Google resource name as returned by
    `list_accessible_locations`, e.g. "locations/12345".
    """
    async with httpx.AsyncClient(timeout=15.0, base_url=settings.GBP_API_BASE_URL) as client:
        response = await client.get(
            f"/{location_resource_name}",
            headers=_auth_headers(access_token),
            params={"readMask": _LOCATION_READ_MASK},
        )
        response.raise_for_status()
        return response.json()
