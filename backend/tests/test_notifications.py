"""Tests for the notifications module:
app/services/notification_service.py + app/routers/notifications.py.

Straightforward CRUD, but with a security-relevant twist: notifications are
scoped per-user (not just per-agency), so two users in the SAME agency must
never see each other's notifications, and marking another user's
notification read must 404 (not leak existence via a 403).
"""

from app.models.notification import NotificationType
from app.services import notification_service


def _create(db, user, agency_id=None, type_=NotificationType.audit_completed, title="Audit done"):
    return notification_service.create_notification(
        db,
        user_id=user.id,
        agency_id=agency_id,
        type=type_,
        title=title,
        message="details here",
    )


def test_list_notifications_only_returns_current_users_notifications(
    client, db, auth_headers, test_agency, test_agency_owner, test_agency_agent
):
    _create(db, test_agency_owner, agency_id=test_agency.id)
    _create(db, test_agency_agent, agency_id=test_agency.id)

    resp = client.get("/api/v1/notifications", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["user_id"] == test_agency_owner.id


def test_list_notifications_ordered_newest_first(client, db, auth_headers, test_agency_owner):
    from datetime import datetime, timedelta, timezone

    first = _create(db, test_agency_owner, title="First")
    second = _create(db, test_agency_owner, title="Second")

    # SQLite's CURRENT_TIMESTAMP server_default only has second resolution,
    # so two inserts in the same test can otherwise tie — set explicit,
    # unambiguous timestamps to make the ordering assertion deterministic.
    now = datetime.now(timezone.utc)
    first.created_at = now - timedelta(seconds=10)
    second.created_at = now
    db.commit()

    resp = client.get("/api/v1/notifications", headers=auth_headers(test_agency_owner))
    body = resp.json()
    assert body[0]["id"] == second.id
    assert body[1]["id"] == first.id


def test_mark_read_on_own_notification_succeeds(client, db, auth_headers, test_agency_owner):
    notification = _create(db, test_agency_owner)
    resp = client.put(
        f"/api/v1/notifications/{notification.id}/read", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 200
    assert resp.json()["is_read"] is True
    assert resp.json()["read_at"] is not None


def test_mark_read_on_another_users_notification_404s_not_leaked(
    client, db, auth_headers, test_agency, test_agency_owner, test_agency_agent
):
    notification = _create(db, test_agency_agent, agency_id=test_agency.id)

    resp = client.put(
        f"/api/v1/notifications/{notification.id}/read", headers=auth_headers(test_agency_owner)
    )
    assert resp.status_code == 404
    # Must not leak the existence of the other user's notification content.
    assert "details here" not in resp.text


def test_mark_all_read_returns_correct_count_and_marks_rows_read(
    client, db, auth_headers, test_agency_owner, test_agency_agent
):
    n1 = _create(db, test_agency_owner, title="One")
    n2 = _create(db, test_agency_owner, title="Two")
    # A notification belonging to a different user must not be counted.
    _create(db, test_agency_agent, title="Not mine")

    resp = client.put("/api/v1/notifications/read-all", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    assert resp.json()["marked_read"] == 2

    db.refresh(n1)
    db.refresh(n2)
    assert n1.is_read is True
    assert n2.is_read is True


def test_mark_all_read_is_idempotent_second_call_returns_zero(
    client, db, auth_headers, test_agency_owner
):
    _create(db, test_agency_owner)
    client.put("/api/v1/notifications/read-all", headers=auth_headers(test_agency_owner))

    second = client.put("/api/v1/notifications/read-all", headers=auth_headers(test_agency_owner))
    assert second.json()["marked_read"] == 0


def test_list_notifications_empty_for_new_user(client, auth_headers, test_agency_owner):
    resp = client.get("/api/v1/notifications", headers=auth_headers(test_agency_owner))
    assert resp.status_code == 200
    assert resp.json() == []
