"""Deterministic GBP audit scoring.

PURE, DETERMINISTIC, NO AI DEPENDENCY — per PRP constraint #2, the score
produced here must be reproducible from `snapshot_data` alone, independent
of any AI provider. Nothing in this module touches the database, the
network, or an AI client.

Usage:
    snapshot = build_snapshot(gbp_location, client_business, reviews)
    overall_score, category_breakdown, issues = score_snapshot(snapshot)

`build_snapshot` is the only function that reads ORM objects; everything
else operates solely on the resulting JSON-serializable `snapshot` dict, so
a stored `AuditReport.snapshot_data` can always be re-scored later without
re-fetching the live GBP location/client business/reviews.
"""

from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation
from app.models.review import Review

# ---------------------------------------------------------------------------
# Scoring weights (sum to 100) — named constants so tuning never requires
# hunting for magic numbers scattered through the scoring logic.
# ---------------------------------------------------------------------------

# Completeness (40 pts total): 4 sub-items worth 10 pts each.
POINTS_BUSINESS_NAME = 10
POINTS_PRIMARY_CATEGORY = 10
POINTS_WEBSITE_URL = 10
POINTS_PHONE = 10
MAX_COMPLETENESS = (
    POINTS_BUSINESS_NAME + POINTS_PRIMARY_CATEGORY + POINTS_WEBSITE_URL + POINTS_PHONE
)

# Verification (25 pts total).
MAX_VERIFICATION = 25

# Category richness (15 pts total), tiered by additional-category count.
MAX_CATEGORY_RICHNESS = 15
CATEGORY_RICHNESS_TIER_1_2 = 8  # 1-2 additional categories
CATEGORY_RICHNESS_TIER_0 = 0  # 0 additional categories
_CATEGORY_RICHNESS_TIER_3PLUS_THRESHOLD = 3

# Review engagement (20 pts total).
MAX_REVIEW_ENGAGEMENT = 20
REVIEW_ENGAGEMENT_NO_REVIEWS = 10  # neutral score when there are no reviews yet
REVIEW_REPLY_RATE_WARNING_THRESHOLD = 0.5

MAX_OVERALL_SCORE = (
    MAX_COMPLETENESS + MAX_VERIFICATION + MAX_CATEGORY_RICHNESS + MAX_REVIEW_ENGAGEMENT
)
assert MAX_OVERALL_SCORE == 100


def build_snapshot(
    gbp_location: GbpLocation, client_business: ClientBusiness, reviews: list[Review]
) -> dict:
    """Pure function: extracts a JSON-serializable snapshot dict from live
    ORM objects. Called once by the audit service; the rest of this module
    operates ONLY on the resulting dict (not on ORM objects), which is what
    makes re-scoring from stored `snapshot_data` reproducible later.
    """
    total_reviews = len(reviews)
    replied_reviews = sum(1 for review in reviews if review.is_replied)

    return {
        "business_name": gbp_location.business_name,
        "primary_category": gbp_location.primary_category,
        "additional_categories": list(gbp_location.additional_categories or []),
        "verification_status": (
            gbp_location.verification_status.value
            if gbp_location.verification_status is not None
            else None
        ),
        "website_url": client_business.website_url,
        "phone": client_business.phone,
        "total_reviews": total_reviews,
        "replied_reviews": replied_reviews,
    }


def _score_completeness(snapshot: dict) -> tuple[int, list[dict]]:
    score = 0
    issues: list[dict] = []

    if snapshot.get("business_name"):
        score += POINTS_BUSINESS_NAME
    else:
        issues.append(
            {
                "code": "MISSING_BUSINESS_NAME",
                "severity": "medium",
                "message": "Business name is not set on the GBP listing.",
                "recommendation": "Set a business name that matches your storefront signage exactly.",
            }
        )

    if snapshot.get("primary_category"):
        score += POINTS_PRIMARY_CATEGORY
    else:
        issues.append(
            {
                "code": "MISSING_PRIMARY_CATEGORY",
                "severity": "medium",
                "message": "Primary category is not set on the GBP listing.",
                "recommendation": "Choose the most specific primary category that describes your business.",
            }
        )

    if snapshot.get("website_url"):
        score += POINTS_WEBSITE_URL
    else:
        issues.append(
            {
                "code": "MISSING_WEBSITE_URL",
                "severity": "medium",
                "message": "No website URL is set for this business.",
                "recommendation": "Add a website URL so customers can learn more before visiting.",
            }
        )

    if snapshot.get("phone"):
        score += POINTS_PHONE
    else:
        issues.append(
            {
                "code": "MISSING_PHONE",
                "severity": "medium",
                "message": "No phone number is set for this business.",
                "recommendation": "Add a phone number so customers can contact you directly.",
            }
        )

    return score, issues


def _score_verification(snapshot: dict) -> tuple[int, list[dict]]:
    if snapshot.get("verification_status") == "verified":
        return MAX_VERIFICATION, []

    return (
        0,
        [
            {
                "code": "NOT_VERIFIED",
                "severity": "high",
                "message": "This Google Business Profile listing is not verified.",
                "recommendation": "Complete Google's verification process to unlock full listing visibility.",
            }
        ],
    )


def _score_category_richness(snapshot: dict) -> tuple[int, list[dict]]:
    additional_categories = snapshot.get("additional_categories") or []
    count = len(additional_categories)

    if count == 0:
        return (
            CATEGORY_RICHNESS_TIER_0,
            [
                {
                    "code": "NO_ADDITIONAL_CATEGORIES",
                    "severity": "low",
                    "message": "No additional categories are set on this listing.",
                    "recommendation": "Add relevant additional categories to improve discoverability in search.",
                }
            ],
        )

    if count < _CATEGORY_RICHNESS_TIER_3PLUS_THRESHOLD:
        return CATEGORY_RICHNESS_TIER_1_2, []

    return MAX_CATEGORY_RICHNESS, []


def _score_review_engagement(snapshot: dict) -> tuple[int, list[dict]]:
    total_count = snapshot.get("total_reviews") or 0
    replied_count = snapshot.get("replied_reviews") or 0

    if total_count == 0:
        return (
            REVIEW_ENGAGEMENT_NO_REVIEWS,
            [
                {
                    "code": "NO_REVIEWS_YET",
                    "severity": "low",
                    "message": "This listing has no reviews yet.",
                    "recommendation": "Encourage recent customers to leave a review to build social proof.",
                }
            ],
        )

    reply_rate = replied_count / total_count
    score = round(reply_rate * MAX_REVIEW_ENGAGEMENT)

    issues: list[dict] = []
    if reply_rate < REVIEW_REPLY_RATE_WARNING_THRESHOLD:
        issues.append(
            {
                "code": "LOW_REVIEW_REPLY_RATE",
                "severity": "medium",
                "message": f"Only {round(reply_rate * 100)}% of reviews have been replied to.",
                "recommendation": "Reply to outstanding reviews — responsiveness builds trust with prospective customers.",
            }
        )

    return score, issues


def score_snapshot(snapshot: dict) -> tuple[int, dict, list[dict]]:
    """Returns (overall_score 0-100, category_breakdown, issues).

    Pure function of `snapshot` only — no DB/network access.
    """
    completeness_score, completeness_issues = _score_completeness(snapshot)
    verification_score, verification_issues = _score_verification(snapshot)
    category_richness_score, category_richness_issues = _score_category_richness(snapshot)
    review_engagement_score, review_engagement_issues = _score_review_engagement(snapshot)

    category_breakdown = {
        "completeness": completeness_score,
        "verification": verification_score,
        "category_richness": category_richness_score,
        "review_engagement": review_engagement_score,
    }

    overall_score = max(
        0,
        min(
            100,
            completeness_score
            + verification_score
            + category_richness_score
            + review_engagement_score,
        ),
    )

    issues = [
        *completeness_issues,
        *verification_issues,
        *category_richness_issues,
        *review_engagement_issues,
    ]

    return overall_score, category_breakdown, issues
