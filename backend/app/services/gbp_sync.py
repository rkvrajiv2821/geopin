"""Discovery + sync of GBP locations against Google's Business Profile APIs."""

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.integrations.google_business import get_location_details, list_accessible_locations
from app.models.gbp_location import GbpLocation, GbpSyncStatus, GbpVerificationStatus
from app.services import gbp_oauth_service

logger = logging.getLogger(__name__)

# Google's Location.metadata has no `verificationState` field (confirmed
# against current API docs) -- real verification state (PENDING/COMPLETED/
# FAILED) only lives in the separate Business Profile Verifications API
# (accounts.locations.verifications), which this module doesn't call. As a
# cheap proxy until that's wired up, we map the boolean `hasVoiceOfMerchant`
# metadata field: true implies the location has completed verification and
# has full "Voice of Merchant" access, false means it hasn't (unverified).
# There is no signal here to distinguish "pending" or "suspended" -- both
# collapse to "unverified" until the real Verifications API is integrated.


def _extract_primary_category(raw_location: dict) -> str | None:
    categories = raw_location.get("categories") or {}
    primary = categories.get("primaryCategory") or {}
    return primary.get("displayName")


def _extract_additional_categories(raw_location: dict) -> list[str]:
    categories = raw_location.get("categories") or {}
    additional = categories.get("additionalCategories") or []
    return [cat.get("displayName") for cat in additional if cat.get("displayName")]


def _extract_verification_status(raw_location: dict) -> GbpVerificationStatus:
    has_voice_of_merchant = (raw_location.get("metadata") or {}).get("hasVoiceOfMerchant")
    if has_voice_of_merchant is True:
        return GbpVerificationStatus.verified
    return GbpVerificationStatus.unverified


async def discover_and_link_locations(
    db: Session, client_business_id: int, access_token: str
) -> list[GbpLocation]:
    """Fetch every GBP location visible to `access_token` and upsert them as
    `GbpLocation` rows scoped to `client_business_id`.

    Matches existing rows on the (client_business_id, google_location_id)
    unique constraint: updates in place if found, inserts otherwise.
    """
    raw_locations = await list_accessible_locations(access_token)
    now = datetime.now(timezone.utc)
    linked: list[GbpLocation] = []

    for raw_location in raw_locations:
        google_location_id = raw_location.get("name")  # e.g. "locations/12345"
        if not google_location_id:
            logger.warning(
                "Skipping a GBP location with no resource name for client_business_id=%s",
                client_business_id,
            )
            continue

        existing = (
            db.query(GbpLocation)
            .filter(
                GbpLocation.client_business_id == client_business_id,
                GbpLocation.google_location_id == google_location_id,
            )
            .first()
        )

        fields = {
            "google_account_id": raw_location.get("_google_account_id"),
            "business_name": raw_location.get("title"),
            "primary_category": _extract_primary_category(raw_location),
            "additional_categories": _extract_additional_categories(raw_location),
            "verification_status": _extract_verification_status(raw_location),
            "sync_status": GbpSyncStatus.connected,
            "last_synced_at": now,
        }

        if existing is not None:
            for field, value in fields.items():
                setattr(existing, field, value)
            linked.append(existing)
        else:
            new_location = GbpLocation(
                client_business_id=client_business_id,
                google_location_id=google_location_id,
                **fields,
            )
            db.add(new_location)
            linked.append(new_location)

    db.commit()
    for location in linked:
        db.refresh(location)

    logger.info(
        "Discovered/linked %d GBP location(s) for client_business_id=%s",
        len(linked),
        client_business_id,
    )
    return linked


async def sync_location(db: Session, gbp_location: GbpLocation) -> GbpLocation:
    """Refresh one `GbpLocation`'s data from Google.

    Never lets a Google API failure propagate as a 500 — on any error the
    location is marked `sync_status="error"` and returned as-is (with the
    error logged), so the calling router can still return a 200 with the
    location's current state.
    """
    gbp_location.sync_status = GbpSyncStatus.syncing
    db.commit()

    try:
        access_token = await gbp_oauth_service.get_valid_access_token(
            db, gbp_location.client_business_id
        )
        details = await get_location_details(access_token, gbp_location.google_location_id)

        gbp_location.business_name = details.get("title", gbp_location.business_name)
        gbp_location.primary_category = (
            _extract_primary_category(details) or gbp_location.primary_category
        )
        gbp_location.additional_categories = _extract_additional_categories(details)
        gbp_location.verification_status = _extract_verification_status(details)
        gbp_location.sync_status = GbpSyncStatus.connected
        gbp_location.last_synced_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(gbp_location)
    except Exception:
        logger.error(
            "GBP sync failed for gbp_location_id=%s (client_business_id=%s)",
            gbp_location.id,
            gbp_location.client_business_id,
            exc_info=True,
        )
        gbp_location.sync_status = GbpSyncStatus.error
        db.commit()
        db.refresh(gbp_location)

    return gbp_location
