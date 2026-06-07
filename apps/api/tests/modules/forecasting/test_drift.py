from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch
import uuid

import pytest
from sqlalchemy.orm import Session

from app.modules.forecasting.drift import (
    DRIFT_THRESHOLD_FACTOR,
    check_and_enqueue_retrains,
)
from app.modules.forecasting.models import (
    ForecastJob,
    ForecastResult,
    SalesObservation,
    TrainedModel,
)


def test_threshold_constant_is_one():
    assert DRIFT_THRESHOLD_FACTOR == 1.0


def _seed_active_bundle(db: Session, biz_id: uuid.UUID, baseline_wape: float):
    db.add(TrainedModel(
        id=uuid.uuid4(),
        business_id=biz_id,
        model_kind="lightgbm",
        version="v1",
        storage_uri="s3://bucket/k",
        baseline_wape=baseline_wape,
        is_active=True,
        bundle_schema_version=2,
    ))
    db.flush()


def _seed_pair(db: Session, biz_id: uuid.UUID, *, loc, item, d, actual, predicted, job_id):
    db.add(SalesObservation(
        business_id=biz_id, location_id=loc, item_id=item, date=d, units_sold=actual,
    ))
    db.add(ForecastResult(
        forecast_job_id=job_id, business_id=biz_id, location_id=loc, item_id=item,
        date=d, predicted_units_low=predicted * 0.7,
        predicted_units_expected=predicted, predicted_units_high=predicted * 1.3,
        model_id="lightgbm-quantile-v2",
    ))


def _seed_many_pairs(db, business_id, location_id, item_id, job_id, *, actual, predicted, n=25):
    """Seed n (actual, predicted) pairs within the drift window.

    DRIFT_WINDOW_DAYS=14 gives at most ~15 days, so we create additional item
    rows to produce enough distinct (loc, item, date) tuples to clear
    DRIFT_MIN_PAIRS=20.
    """
    from app.modules.items.models import Item

    today = date.today()
    count = 0
    day_idx = 0
    while count < n:
        d = today - timedelta(days=day_idx % 14)  # stay within the 14-day window
        # create a fresh item for each pair so de-dup key is unique
        extra_item_id = uuid.uuid4()
        db.add(Item(
            id=extra_item_id,
            business_id=business_id,
            name=f"Item-{count}",
            unit="each",
            is_forecastable=True,
        ))
        db.flush()
        _seed_pair(
            db, business_id,
            loc=location_id, item=extra_item_id, d=d,
            actual=actual, predicted=predicted,
            job_id=job_id,
        )
        count += 1
        day_idx += 1
    db.flush()


def test_drift_fires_when_live_exceeds_baseline(db, business_id, location_id, item_id):
    _seed_active_bundle(db, business_id, baseline_wape=0.10)

    job = ForecastJob(
        id=uuid.uuid4(), business_id=business_id, status="completed",
        horizon_days=7, model_id="lightgbm-quantile-v2",
    )
    db.add(job)
    db.flush()

    # actual=10, predicted=14 → WAPE ≈ 0.40, well above baseline_wape=0.10
    _seed_many_pairs(db, business_id, location_id, item_id, job.id, actual=10.0, predicted=14.0)

    with patch("app.modules.jobs.queue.enqueue_model_training") as enq:
        summary = check_and_enqueue_retrains(db)
        assert summary[str(business_id)]["action"] == "retrain_enqueued"
        enq.assert_called_once()


def test_drift_does_not_fire_when_live_below_baseline(db, business_id, location_id, item_id):
    _seed_active_bundle(db, business_id, baseline_wape=0.50)

    job = ForecastJob(
        id=uuid.uuid4(), business_id=business_id, status="completed",
        horizon_days=7, model_id="lightgbm-quantile-v2",
    )
    db.add(job)
    db.flush()

    # actual=10, predicted=10.5 → WAPE ≈ 0.05, well below baseline_wape=0.50
    _seed_many_pairs(db, business_id, location_id, item_id, job.id, actual=10.0, predicted=10.5)

    with patch("app.modules.jobs.queue.enqueue_model_training") as enq:
        summary = check_and_enqueue_retrains(db)
        assert summary[str(business_id)]["action"] == "ok"
        enq.assert_not_called()
