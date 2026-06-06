"""Smoke tests for endpoints added specifically to power the Next.js dashboard.

These cover the surface that didn't previously exist: forecast/backtest job
lists, supplier-order list, notifications mark-all-read, weather status,
POS connection list, email status, and the /me + PATCH /businesses flows.
"""

from __future__ import annotations

import uuid


def test_me_returns_current_user(client, test_user):
    resp = client.get("/api/v1/me")
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["email"] == test_user.email
    assert body["memberships"] == []


def test_patch_business_updates_fields(client):
    create = client.post(
        "/api/v1/businesses",
        json={"name": "Patchable", "slug": "patchable-bus"},
    )
    bid = create.json()["id"]
    resp = client.patch(
        f"/api/v1/businesses/{bid}",
        json={"name": "Renamed", "timezone": "America/New_York"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "Renamed"
    assert body["timezone"] == "America/New_York"


def test_forecast_jobs_list_filter_by_status(client, business_id):
    # Create a forecast job — the underlying engine is the test_mock.
    resp = client.post(
        f"/api/v1/businesses/{business_id}/forecast-jobs",
        json={"horizon_days": 7},
    )
    assert resp.status_code == 202

    list_resp = client.get(f"/api/v1/businesses/{business_id}/forecast-jobs")
    assert list_resp.status_code == 200
    body = list_resp.json()
    assert body["total"] >= 1
    assert all("status" in j for j in body["items"])

    filtered = client.get(
        f"/api/v1/businesses/{business_id}/forecast-jobs?status=queued"
    )
    assert filtered.status_code == 200
    for item in filtered.json()["items"]:
        assert item["status"] == "queued"


def test_backtest_jobs_list(client, business_id):
    resp = client.post(
        f"/api/v1/businesses/{business_id}/backtest-jobs",
        json={"holdout_days": 7},
    )
    assert resp.status_code == 202
    list_resp = client.get(f"/api/v1/businesses/{business_id}/backtest-jobs")
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] >= 1


def test_supplier_orders_list_empty(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/supplier-orders")
    assert resp.status_code == 200
    assert resp.json()["items"] == []


def test_notifications_mark_all_read(client, db, business_id):
    from app.modules.notifications.models import Notification

    for i in range(3):
        db.add(
            Notification(
                business_id=business_id,
                kind="forecast.completed",
                title=f"Notification {i}",
                body="body",
                is_read=False,
            )
        )
    db.commit()

    unread = client.get(
        f"/api/v1/businesses/{business_id}/notifications/unread-count"
    )
    assert unread.json()["unread"] == 3

    mark_all = client.post(
        f"/api/v1/businesses/{business_id}/notifications/mark-all-read"
    )
    assert mark_all.status_code == 200
    assert mark_all.json()["updated"] == 3

    unread_after = client.get(
        f"/api/v1/businesses/{business_id}/notifications/unread-count"
    )
    assert unread_after.json()["unread"] == 0


def test_weather_status_lists_locations(client, business_id, location_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/weather/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "open_meteo"
    assert len(body["locations"]) == 1
    loc = body["locations"][0]
    assert loc["location_id"] == str(location_id)
    assert loc["has_coordinates"] is True
    # No covariates have been ingested yet — all weather kinds should be missing.
    assert set(loc["missing_kinds"]) == {
        "temp_high_c",
        "temp_low_c",
        "precipitation_mm",
        "snowfall_mm",
        "wind_speed_kph",
        "humidity_pct",
    }


def test_pos_connections_list_empty(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/pos/connections")
    assert resp.status_code == 200
    assert resp.json()["items"] == []
    runs = client.get(f"/api/v1/businesses/{business_id}/pos/sync-runs")
    assert runs.status_code == 200
    assert runs.json()["items"] == []


def test_email_status_reports_provider(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/email/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] in {"fake", "resend", "postmark"}
    assert "from_address" in body


def test_forecast_csv_export_unknown_job_returns_404(client, business_id):
    resp = client.get(
        f"/api/v1/businesses/{business_id}/forecast-jobs/{uuid.uuid4()}/results.csv"
    )
    assert resp.status_code == 404
