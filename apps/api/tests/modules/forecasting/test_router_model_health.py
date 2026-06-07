from __future__ import annotations

from datetime import date, timedelta
import uuid

import pytest


def test_model_health_cold_start(client, business_id):
    """No active bundle → status='cold_start' with null model fields."""
    resp = client.get(f"/api/v1/businesses/{business_id}/forecasting/model-health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "cold_start"
    assert body["model_id"] is None
    assert body["baseline_wape"] is None


def test_model_health_healthy(client, db, business_id):
    from app.modules.forecasting.models import TrainedModel

    db.add(TrainedModel(
        id=uuid.uuid4(), business_id=business_id, model_kind="lightgbm",
        version="20260606T120000Z", storage_uri="s3://bucket/k",
        baseline_wape=0.18, is_active=True, bundle_schema_version=2,
        training_start_date=date.today() - timedelta(days=90),
        training_end_date=date.today() - timedelta(days=1),
    ))
    db.flush()
    resp = client.get(f"/api/v1/businesses/{business_id}/forecasting/model-health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"healthy", "no_live_data"}
    assert body["model_id"] == "lightgbm-quantile-v2"
    assert body["baseline_wape"] == pytest.approx(0.18)
    assert body["bundle_schema_version"] == 2
