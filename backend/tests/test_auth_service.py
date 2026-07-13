"""Direct unit tests against app.services.auth_service for branches not
easily reached through the HTTP layer (agency-slug collision handling and
the Google-login user-matching/account-linking logic). No network calls are
made here — `get_or_create_user_from_google` takes an already-exchanged
profile dict, it never calls Google itself."""

import pytest

from app.exceptions import ConflictError
from app.models.user import UserRole
from app.schemas.auth import RegisterRequest
from app.services import auth_service
from app.services.auth_service import InvalidCredentialsError


def test_register_agency_dedupes_slug_collision(client, db):
    first = auth_service.register_agency(
        db,
        RegisterRequest(
            agency_name="Same Name Co",
            email="first@same-name-co.com",
            password="password123",
            full_name="First",
        ),
    )
    second = auth_service.register_agency(
        db,
        RegisterRequest(
            agency_name="Same Name Co",
            email="second@same-name-co.com",
            password="password123",
            full_name="Second",
        ),
    )
    assert first.agency.slug == "same-name-co"
    assert second.agency.slug == "same-name-co-2"


def test_get_or_create_user_from_google_matches_by_google_id(db, test_agency_owner):
    test_agency_owner.google_id = "google-sub-123"
    db.commit()

    user = auth_service.get_or_create_user_from_google(
        db, {"google_id": "google-sub-123", "email": "someone-else@example.com"}
    )
    assert user.id == test_agency_owner.id


def test_get_or_create_user_from_google_falls_back_to_email_and_links_id(db, test_agency_owner):
    assert test_agency_owner.google_id is None

    user = auth_service.get_or_create_user_from_google(
        db,
        {
            "google_id": "brand-new-google-sub",
            "email": test_agency_owner.email,
            "avatar_url": "https://example.com/avatar.png",
        },
    )
    assert user.id == test_agency_owner.id
    db.refresh(test_agency_owner)
    assert test_agency_owner.google_id == "brand-new-google-sub"
    assert test_agency_owner.avatar_url == "https://example.com/avatar.png"


def test_get_or_create_user_from_google_unknown_account_raises_conflict(db):
    with pytest.raises(ConflictError):
        auth_service.get_or_create_user_from_google(
            db, {"google_id": "nobody-sub", "email": "nobody@nowhere.example"}
        )


def test_get_or_create_user_from_google_inactive_account_rejected(db, test_agency_owner):
    test_agency_owner.is_active = False
    db.commit()

    with pytest.raises(InvalidCredentialsError):
        auth_service.get_or_create_user_from_google(
            db, {"google_id": "whatever", "email": test_agency_owner.email}
        )


def test_rotate_refresh_token_rejects_access_token_type(db, test_agency_owner):
    from app.auth.jwt import create_access_token

    access_token = create_access_token(test_agency_owner.id)
    with pytest.raises(InvalidCredentialsError):
        auth_service.rotate_refresh_token(db, access_token)


def test_rotate_refresh_token_rejects_inactive_user(db, test_agency_owner):
    raw_refresh = auth_service.create_refresh_token_record(db, test_agency_owner.id)
    test_agency_owner.is_active = False
    db.commit()

    with pytest.raises(InvalidCredentialsError):
        auth_service.rotate_refresh_token(db, raw_refresh)


def test_authenticate_user_rejects_user_with_no_password(db, test_client_business):
    from app.models.user import User

    passwordless = User(
        email="no-password@example.com",
        hashed_password=None,
        role=UserRole.client_owner,
        client_business_id=test_client_business.id,
        is_active=True,
    )
    db.add(passwordless)
    db.commit()

    with pytest.raises(InvalidCredentialsError):
        auth_service.authenticate_user(db, "no-password@example.com", "anything")
