from __future__ import annotations

import uuid
from unittest.mock import patch


def test_create_forecast_job(client, business_id):
    with patch("app.modules.forecasting.router.enqueue_forecast_job"):
        resp = client.post(
            f"/api/v1/businesses/{business_id}/forecast-jobs",
            json={"horizon_days": 7},
        )
    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "queued"
    assert data["horizon_days"] == 7


def test_get_forecast_job(client, business_id):
    with patch("app.modules.forecasting.router.enqueue_forecast_job"):
        create_resp = client.post(
            f"/api/v1/businesses/{business_id}/forecast-jobs",
            json={"horizon_days": 14},
        )
    job_id = create_resp.json()["id"]
    resp = client.get(f"/api/v1/businesses/{business_id}/forecast-jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == job_id


def test_get_forecast_job_not_found(client, business_id):
    resp = client.get(f"/api/v1/businesses/{business_id}/forecast-jobs/{uuid.uuid4()}")
    assert resp.status_code == 404


def test_forecast_job_results_empty(client, business_id):
    with patch("app.modules.forecasting.router.enqueue_forecast_job"):
        create_resp = client.post(
            f"/api/v1/businesses/{business_id}/forecast-jobs",
            json={"horizon_days": 7},
        )
    job_id = create_resp.json()["id"]
    resp = client.get(f"/api/v1/businesses/{business_id}/forecast-jobs/{job_id}/results")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


def test_forecast_job_tenant_isolation(client, business_id):
    other_resp = client.post("/api/v1/businesses", json={"name": "Other", "slug": "other-fcast"})
    other_id = other_resp.json()["id"]
    with patch("app.modules.forecasting.router.enqueue_forecast_job"):
        create_resp = client.post(
            f"/api/v1/businesses/{business_id}/forecast-jobs",
            json={"horizon_days": 7},
        )
    job_id = create_resp.json()["id"]
    resp = client.get(f"/api/v1/businesses/{other_id}/forecast-jobs/{job_id}")
    assert resp.status_code == 404
