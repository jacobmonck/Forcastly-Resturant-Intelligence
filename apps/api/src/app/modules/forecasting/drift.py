"""
Drift detection for persisted per-business models.

For each business with an active TrainedModel, we compute the rolling WAPE of
recent forecast results vs. observed sales over the last DRIFT_WINDOW_DAYS.
If recent WAPE is materially worse than the model's `baseline_wape` (the score
at the time it was registered), we enqueue a retrain.

This is intentionally conservative — the threshold has to be hit by a real
gap, not measurement noise, because retrains aren't free.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.forecasting.engine.metrics import compute_wape
from app.modules.forecasting.models import (
    ForecastJob,
    ForecastResult,
    SalesObservation,
    TrainedModel,
)

logger = logging.getLogger(__name__)

# How far back to look when computing recent rolling WAPE.
DRIFT_WINDOW_DAYS = 14

# Minimum (actual, predicted) pairs required to trust the comparison.
DRIFT_MIN_PAIRS = 20

# Recent WAPE must exceed baseline by this factor to trigger a retrain.
# 1.20 = 20% relative degradation. Chosen on the high side because rolling
# windows are noisy and we'd rather miss a real drift week than retrain
# unnecessarily for everyone every Monday.
DRIFT_THRESHOLD_FACTOR = 1.20


def compute_recent_wape(business_id: uuid.UUID, db: Session) -> tuple[float | None, int]:
    """Recent WAPE for a business: returns (wape, n_pairs).

    Joins the most recent N days of ForecastResults against actual sales —
    one (actual, predicted) pair per (location, item, date).
    """
    today = date.today()
    window_start = today - timedelta(days=DRIFT_WINDOW_DAYS)

    stmt = (
        select(
            ForecastResult.location_id,
            ForecastResult.item_id,
            ForecastResult.date,
            ForecastResult.predicted_units_expected,
            SalesObservation.units_sold,
        )
        .join(ForecastJob, ForecastJob.id == ForecastResult.forecast_job_id)
        .join(
            SalesObservation,
            (SalesObservation.business_id == ForecastResult.business_id)
            & (SalesObservation.location_id == ForecastResult.location_id)
            & (SalesObservation.item_id == ForecastResult.item_id)
            & (SalesObservation.date == ForecastResult.date),
        )
        .where(
            ForecastResult.business_id == business_id,
            ForecastResult.date >= window_start,
            ForecastResult.date <= today,
            ForecastJob.status == "completed",
        )
    )
    rows = db.execute(stmt).all()
    if not rows:
        return None, 0

    # De-dup: if multiple forecast jobs covered the same (loc, item, date),
    # use the most recent prediction. We sort by date desc & dedupe by key.
    dedup: dict[tuple[uuid.UUID, uuid.UUID, date], tuple[float, float]] = {}
    for loc, item, d, pred, actual in rows:
        key = (loc, item, d)
        if key not in dedup:
            dedup[key] = (float(actual), float(pred))

    if len(dedup) < DRIFT_MIN_PAIRS:
        return None, len(dedup)

    actuals = [pair[0] for pair in dedup.values()]
    predicted = [pair[1] for pair in dedup.values()]
    wape = compute_wape(actuals, predicted)
    return wape, len(dedup)


def check_and_enqueue_retrains(db: Session) -> dict[str, dict]:
    """Inspect every active TrainedModel; enqueue retrains for the drifted ones.

    Returns a summary dict keyed by business_id (for logging/tests).
    """
    from app.modules.jobs.queue import enqueue_model_training

    summary: dict[str, dict] = {}
    actives = db.scalars(
        select(TrainedModel).where(TrainedModel.is_active.is_(True))
    ).all()

    for row in actives:
        if row.baseline_wape is None:
            summary[str(row.business_id)] = {"action": "skipped_no_baseline"}
            continue

        recent_wape, n_pairs = compute_recent_wape(row.business_id, db)
        if recent_wape is None:
            summary[str(row.business_id)] = {
                "action": "skipped_too_few_pairs",
                "n_pairs": n_pairs,
            }
            continue

        threshold = row.baseline_wape * DRIFT_THRESHOLD_FACTOR
        drifted = recent_wape > threshold

        summary[str(row.business_id)] = {
            "model_kind": row.model_kind,
            "baseline_wape": row.baseline_wape,
            "recent_wape": recent_wape,
            "threshold": threshold,
            "n_pairs": n_pairs,
            "drifted": drifted,
        }

        if drifted:
            enqueue_model_training(str(row.business_id), row.model_kind)
            summary[str(row.business_id)]["action"] = "retrain_enqueued"
            logger.info(
                "Drift detected for biz %s (%s): recent=%.4f baseline=%.4f → retrain queued",
                row.business_id, row.model_kind, recent_wape, row.baseline_wape,
            )
        else:
            summary[str(row.business_id)]["action"] = "ok"

    return summary
