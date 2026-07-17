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
  - `list_reviews` / `reply_to_review` (added for Module 8, the AI review
    responder) target `settings.GBP_REVIEWS_API_BASE_URL`
    (`mybusiness.googleapis.com/v4`), the separate legacy My Business API
    v4 host — confirmed against Google's current REST reference that
    reviews were never migrated to the newer Business Information API used
    by the rest of this module. Resource paths follow the v4 shape
    `accounts/{accountId}/locations/{locationId}/reviews[/{reviewId}]`.
    Response field names (`reviewId`/`name`, `reviewer.displayName`,
    `reviewer.profilePhotoUrl`, `starRating` as a `ONE`..`FIVE` enum
    string, `comment`, `createTime`) are inferred from the documented
    legacy Review resource schema and still unverified against a live call.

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


async def update_location_profile(
    access_token: str,
    location_resource_name: str,
    description: str,
    categories: list[str],
) -> dict:
    """Push a generated description + category list to a GBP location.

    ASSUMPTION / UNVERIFIED EXTERNAL API SHAPE (flag for later validation):
    the older My Business API v4 `Location` resource had a plain
    "description"-like field directly on the location; the current Business
    Information API v1 `Location` resource this module targets does not.
    The closest documented equivalent is `profile.description` on the
    `Location` resource. This function assumes that shape:

        PATCH /{location_resource_name}?updateMask=profile.description,categories
        {
          "profile": {"description": "..."},
          "categories": {
            "primaryCategory": {"displayName": "..."},
            "additionalCategories": [{"displayName": "..."}, ...]
          }
        }

    It also assumes `categories.primaryCategory`/`additionalCategories`
    accept a bare `{"displayName": ...}` object rather than requiring a
    resolved Google `categoryId` (Google's real API generally expects a
    `categoryId` from its category taxonomy, not a free-text display name —
    resolving display names to category ids would require an additional
    Category Search API call not implemented here). **This should be
    validated against Google's current API docs/a live call before going
    live**, consistent with the other ASSUMPTION notes in this module.

    `categories[0]` (if present) is sent as `primaryCategory`; any remaining
    entries are sent as `additionalCategories`.
    """
    primary_category = None
    additional_categories: list[dict[str, str]] = []
    if categories:
        primary_category = {"displayName": categories[0]}
        additional_categories = [{"displayName": name} for name in categories[1:]]

    body: dict = {
        "profile": {"description": description},
        "categories": {
            "primaryCategory": primary_category,
            "additionalCategories": additional_categories,
        },
    }

    async with httpx.AsyncClient(timeout=15.0, base_url=settings.GBP_API_BASE_URL) as client:
        response = await client.patch(
            f"/{location_resource_name}",
            headers=_auth_headers(access_token),
            params={"updateMask": "profile.description,categories"},
            json=body,
        )
        response.raise_for_status()
        return response.json()


async def list_reviews(
    access_token: str, account_resource_name: str, location_resource_name: str
) -> list[dict]:
    """Fetch reviews for a single GBP location (Module 8: AI review responder).

    Targets the legacy My Business API v4 host
    (`settings.GBP_REVIEWS_API_BASE_URL`), NOT `settings.GBP_API_BASE_URL` —
    see module docstring:

        GET /{account_resource_name}/{location_resource_name}/reviews

    returning `{"reviews": [...], "nextPageToken": ...}`. Pagination is not
    implemented here (matching `list_accessible_locations`'s single-page
    fetch of locations-per-account) — this MVP fetches a single page only.

    `account_resource_name` / `location_resource_name` are the Google
    resource names as stored on `GbpLocation.google_account_id` /
    `GbpLocation.google_location_id`, e.g. "accounts/123" / "locations/456".

    Each returned dict is a raw Google "Review" resource. Callers
    (`app.services.review_service.sync_reviews`) are responsible for mapping
    these onto `Review` rows.
    """
    async with httpx.AsyncClient(
        timeout=15.0, base_url=settings.GBP_REVIEWS_API_BASE_URL
    ) as client:
        response = await client.get(
            f"/{account_resource_name}/{location_resource_name}/reviews",
            headers=_auth_headers(access_token),
        )
        response.raise_for_status()
        return response.json().get("reviews", [])


async def reply_to_review(access_token: str, review_resource_name: str, reply_text: str) -> dict:
    """Publish (or overwrite) the business's reply to a single review.

    Targets the legacy My Business API v4 host
    (`settings.GBP_REVIEWS_API_BASE_URL`), NOT `settings.GBP_API_BASE_URL` —
    see module docstring. Assumes Google's documented `Reviews.updateReply`
    shape:

        PUT /{review_resource_name}/reply
        {"comment": "<reply_text>"}

    `review_resource_name` is the full v4 resource name for the review being
    replied to (e.g. "accounts/123/locations/456/reviews/789", as returned
    in a review's `name` field from `list_reviews`), NOT including the
    trailing `/reply` segment — that is appended here.
    """
    async with httpx.AsyncClient(
        timeout=15.0, base_url=settings.GBP_REVIEWS_API_BASE_URL
    ) as client:
        response = await client.put(
            f"/{review_resource_name}/reply",
            headers=_auth_headers(access_token),
            json={"comment": reply_text},
        )
        response.raise_for_status()
        return response.json()
