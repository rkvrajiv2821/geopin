"""Tests for the deterministic scoring engine (app/services/scoring.py).

PURE FUNCTIONS — no DB, no mocking. `build_snapshot`/`score_snapshot` are
tested directly against hand-built ORM objects (never added to a session —
these models just need attribute access, not persistence) and hand-built
snapshot dicts, per PRP constraint #2: the score must be reproducible from
`snapshot_data` alone, independent of any AI provider.
"""

from app.models.client_business import ClientBusiness
from app.models.gbp_location import GbpLocation, GbpVerificationStatus
from app.models.review import Review
from app.services import scoring


def _full_location() -> GbpLocation:
    return GbpLocation(
        business_name="Joe's Pizza",
        primary_category="Pizza Restaurant",
        additional_categories=["Italian Restaurant", "Restaurant", "Takeout"],
        verification_status=GbpVerificationStatus.verified,
    )


def _empty_location() -> GbpLocation:
    return GbpLocation(
        business_name=None,
        primary_category=None,
        additional_categories=None,
        verification_status=GbpVerificationStatus.unverified,
    )


def _full_client_business() -> ClientBusiness:
    return ClientBusiness(name="Joe's Pizza", website_url="https://joespizza.com", phone="555-1234")


def _empty_client_business() -> ClientBusiness:
    return ClientBusiness(name="Joe's Pizza", website_url=None, phone=None)


def _review(is_replied: bool) -> Review:
    return Review(rating=5, is_replied=is_replied)


# ---------------------------------------------------------------------------
# build_snapshot
# ---------------------------------------------------------------------------
def test_build_snapshot_extracts_expected_fields():
    location = _full_location()
    client_business = _full_client_business()
    reviews = [_review(True), _review(False)]

    snapshot = scoring.build_snapshot(location, client_business, reviews)

    assert snapshot == {
        "business_name": "Joe's Pizza",
        "primary_category": "Pizza Restaurant",
        "additional_categories": ["Italian Restaurant", "Restaurant", "Takeout"],
        "verification_status": "verified",
        "website_url": "https://joespizza.com",
        "phone": "555-1234",
        "total_reviews": 2,
        "replied_reviews": 1,
    }


def test_build_snapshot_handles_none_additional_categories_and_verification():
    location = _empty_location()
    client_business = _empty_client_business()

    snapshot = scoring.build_snapshot(location, client_business, [])

    assert snapshot["additional_categories"] == []
    assert snapshot["verification_status"] == "unverified"
    assert snapshot["total_reviews"] == 0
    assert snapshot["replied_reviews"] == 0


def test_build_snapshot_verification_status_none_when_unset():
    location = _empty_location()
    location.verification_status = None
    client_business = _empty_client_business()

    snapshot = scoring.build_snapshot(location, client_business, [])
    assert snapshot["verification_status"] is None


# ---------------------------------------------------------------------------
# score_snapshot — full completeness scores near 100
# ---------------------------------------------------------------------------
def test_full_completeness_snapshot_scores_100():
    location = _full_location()
    client_business = _full_client_business()
    reviews = [_review(True), _review(True), _review(True), _review(True)]

    snapshot = scoring.build_snapshot(location, client_business, reviews)
    overall_score, category_breakdown, issues = scoring.score_snapshot(snapshot)

    assert overall_score == 100
    assert issues == []
    assert category_breakdown == {
        "completeness": 40,
        "verification": 25,
        "category_richness": 15,
        "review_engagement": 20,
    }


# ---------------------------------------------------------------------------
# score_snapshot — empty snapshot scores low with expected issue codes
# ---------------------------------------------------------------------------
def test_empty_snapshot_scores_low_with_expected_issue_codes():
    location = _empty_location()
    client_business = _empty_client_business()

    snapshot = scoring.build_snapshot(location, client_business, [])
    overall_score, category_breakdown, issues = scoring.score_snapshot(snapshot)

    # completeness=0, verification=0, category_richness=0, review_engagement=10 (neutral, no reviews)
    assert overall_score == 10
    assert category_breakdown == {
        "completeness": 0,
        "verification": 0,
        "category_richness": 0,
        "review_engagement": 10,
    }

    issue_codes = {issue["code"] for issue in issues}
    assert issue_codes == {
        "MISSING_BUSINESS_NAME",
        "MISSING_PRIMARY_CATEGORY",
        "MISSING_WEBSITE_URL",
        "MISSING_PHONE",
        "NOT_VERIFIED",
        "NO_ADDITIONAL_CATEGORIES",
        "NO_REVIEWS_YET",
    }


# ---------------------------------------------------------------------------
# category_breakdown always sums to overall_score
# ---------------------------------------------------------------------------
def test_category_breakdown_sums_to_overall_score_full():
    location = _full_location()
    client_business = _full_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [_review(True)])
    overall_score, category_breakdown, _issues = scoring.score_snapshot(snapshot)
    assert sum(category_breakdown.values()) == overall_score


def test_category_breakdown_sums_to_overall_score_empty():
    location = _empty_location()
    client_business = _empty_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [])
    overall_score, category_breakdown, _issues = scoring.score_snapshot(snapshot)
    assert sum(category_breakdown.values()) == overall_score


def test_category_breakdown_sums_to_overall_score_partial():
    location = _full_location()
    location.additional_categories = ["Italian Restaurant"]  # tier 1-2
    client_business = _full_client_business()
    reviews = [_review(True), _review(False), _review(False)]
    snapshot = scoring.build_snapshot(location, client_business, reviews)
    overall_score, category_breakdown, _issues = scoring.score_snapshot(snapshot)
    assert sum(category_breakdown.values()) == overall_score


# ---------------------------------------------------------------------------
# Score is always clamped 0-100
# ---------------------------------------------------------------------------
def test_score_always_clamped_0_to_100():
    cases = [
        (_full_location(), _full_client_business(), [_review(True)] * 10),
        (_empty_location(), _empty_client_business(), []),
        (_full_location(), _empty_client_business(), [_review(False)] * 5),
    ]
    for location, client_business, reviews in cases:
        snapshot = scoring.build_snapshot(location, client_business, reviews)
        overall_score, _breakdown, _issues = scoring.score_snapshot(snapshot)
        assert 0 <= overall_score <= 100


# ---------------------------------------------------------------------------
# Category richness tiers
# ---------------------------------------------------------------------------
def test_category_richness_zero_additional_categories():
    location = _full_location()
    location.additional_categories = []
    client_business = _full_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [])
    _score, breakdown, issues = scoring.score_snapshot(snapshot)
    assert breakdown["category_richness"] == 0
    assert any(i["code"] == "NO_ADDITIONAL_CATEGORIES" for i in issues)


def test_category_richness_one_to_two_additional_categories():
    location = _full_location()
    location.additional_categories = ["Italian Restaurant"]
    client_business = _full_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [])
    _score, breakdown, issues = scoring.score_snapshot(snapshot)
    assert breakdown["category_richness"] == 8
    assert not any(i["code"] == "NO_ADDITIONAL_CATEGORIES" for i in issues)


def test_category_richness_three_plus_additional_categories():
    location = _full_location()
    location.additional_categories = ["A", "B", "C"]
    client_business = _full_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [])
    _score, breakdown, _issues = scoring.score_snapshot(snapshot)
    assert breakdown["category_richness"] == 15


# ---------------------------------------------------------------------------
# Review engagement
# ---------------------------------------------------------------------------
def test_review_engagement_no_reviews_yields_neutral_score_and_issue():
    location = _full_location()
    client_business = _full_client_business()
    snapshot = scoring.build_snapshot(location, client_business, [])
    _score, breakdown, issues = scoring.score_snapshot(snapshot)
    assert breakdown["review_engagement"] == 10
    assert any(i["code"] == "NO_REVIEWS_YET" for i in issues)


def test_review_engagement_low_reply_rate_flags_issue():
    location = _full_location()
    client_business = _full_client_business()
    reviews = [_review(True), _review(False), _review(False)]  # 1/3 replied
    snapshot = scoring.build_snapshot(location, client_business, reviews)
    _score, breakdown, issues = scoring.score_snapshot(snapshot)
    assert breakdown["review_engagement"] == round((1 / 3) * 20)
    assert any(i["code"] == "LOW_REVIEW_REPLY_RATE" for i in issues)


def test_review_engagement_high_reply_rate_no_issue():
    location = _full_location()
    client_business = _full_client_business()
    reviews = [_review(True), _review(True), _review(False)]  # 2/3 replied
    snapshot = scoring.build_snapshot(location, client_business, reviews)
    _score, breakdown, issues = scoring.score_snapshot(snapshot)
    assert breakdown["review_engagement"] == round((2 / 3) * 20)
    assert not any(i["code"] == "LOW_REVIEW_REPLY_RATE" for i in issues)
