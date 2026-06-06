"""
Rolling backtest evaluator — the "champion/challenger" core.

For each `horizon_bucket` (short/medium/long) we race every engine in
`CANDIDATE_ENGINES` against the business's own recent history. Whichever
engine produces the lowest WAPE on that holdout wins and gets written to
`forecast_engine_choices`, where `engine_selector.pick_engine_for` will
find it next time a forecast or backtest job is created.

Design notes
------------
* Each candidate run is a real `BacktestJob` row with `is_evaluation=True`.
  Keeping the audit trail means we can later inspect "why did we pick
  LightGBM for this business" by reading the actual jobs and their results.
  The default list endpoint filters these out so they don't clutter the UI.
* Backtests run inline inside the worker process — 3 buckets × 3 engines = 9
  backtests per business. Weekly cadence keeps this cheap.
* If an engine errors out (missing dependency, too little data) we record
  the failure and continue. A bucket where every engine fails is left
  un-decided — the selector will keep using the vertical/global default.
* The holdout for each bucket equals the bucket's nominal horizon. We're
  asking: "how accurate is this engine when predicting N days out?" and
  the only honest answer comes from actually holding out N days.
"""

from __future__ import annotations

import logging
import uuid
from typing import cast

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.modules.forecasting.engine import CANDIDATE_ENGINES
from app.modules.forecasting.engine_selector import HorizonBucket
from app.modules.forecasting.models import BacktestMetric, ForecastEngineChoice
from app.modules.forecasting.schemas import BacktestJobCreate
from app.modules.forecasting.service import BacktestService
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

# How many trailing days to hold out for each bucket. Long-bucket holdout is
# capped at 21 (not 30) because most tenants have 90d of history; carving out
# 30 leaves too little context for the heavier models.
BUCKET_HOLDOUT_DAYS: dict[HorizonBucket, int] = {
    "short": 7,
    "medium": 14,
    "long": 21,
}


def evaluate_business(business_id: uuid.UUID, db: Session) -> dict:
    """Run the full champion/challenger sweep for one business.

    Returns a per-bucket summary like::

        {
          "short":  {"winner": "chronos",  "metrics": {"chronos": {...}, "lightgbm": {...}}},
          "medium": {"winner": "lightgbm", "metrics": {...}},
          "long":   {"winner": None,       "metrics": {}, "error": "no series"},
        }

    Side effect: upserts one `forecast_engine_choices` row per bucket that had
    at least one successful candidate run.
    """
    summary: dict[str, dict] = {}
    svc = BacktestService(db)

    for bucket, holdout_days in BUCKET_HOLDOUT_DAYS.items():
        per_engine: dict[str, dict] = {}
        for engine_name in CANDIDATE_ENGINES:
            metrics = _run_candidate(
                svc=svc,
                db=db,
                business_id=business_id,
                engine_name=engine_name,
                holdout_days=holdout_days,
            )
            if metrics is not None:
                per_engine[engine_name] = metrics

        if per_engine:
            winner = min(per_engine, key=lambda e: per_engine[e]["wape"])
            _upsert_choice(
                db=db,
                business_id=business_id,
                bucket=bucket,
                winner=winner,
                metrics=per_engine,
            )
            summary[bucket] = {"winner": winner, "metrics": per_engine}
        else:
            summary[bucket] = {"winner": None, "metrics": {}}

    db.commit()
    return summary


def _run_candidate(
    *,
    svc: BacktestService,
    db: Session,
    business_id: uuid.UUID,
    engine_name: str,
    holdout_days: int,
) -> dict | None:
    """Run one engine through one holdout, return its overall metrics or None on failure.

    None means either the engine errored or it produced no comparable metric
    (e.g. the holdout window was all-zeros so WAPE is undefined). Both are
    correctly excluded from the winner-selection comparison.
    """
    # Lazy import avoids the workers->modules->workers cycle that would
    # otherwise form at module load time.
    from app.workers.tasks.forecast_tasks import _execute_backtest

    try:
        payload = BacktestJobCreate(holdout_days=holdout_days)
        job = svc.create_job(
            business_id,
            payload,
            engine_override=engine_name,
            is_evaluation=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "Evaluator: could not create backtest job for biz=%s engine=%s: %s",
            business_id, engine_name, exc,
        )
        return None

    job.status = "running"
    job.started_at = utcnow()
    db.commit()

    try:
        _execute_backtest(db, job)
        job.status = "completed"
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "Evaluator: backtest failed biz=%s engine=%s holdout=%s: %s",
            business_id, engine_name, holdout_days, exc,
        )
        job.status = "failed"
        job.error_message = str(exc)[:2000]
    finally:
        job.completed_at = utcnow()
        db.commit()

    if job.status != "completed":
        return None

    overall = db.scalar(
        select(BacktestMetric).where(
            BacktestMetric.backtest_job_id == job.id,
            BacktestMetric.scope == "overall",
        )
    )
    if overall is None or overall.wape is None:
        return None

    return {
        "wape": float(overall.wape),
        "mae": float(overall.mae) if overall.mae is not None else None,
        "rmse": float(overall.rmse) if overall.rmse is not None else None,
        "mean_error": float(overall.mean_error) if overall.mean_error is not None else None,
        "n_observations": int(overall.n_observations),
        "backtest_job_id": str(job.id),
    }


def _upsert_choice(
    *,
    db: Session,
    business_id: uuid.UUID,
    bucket: HorizonBucket,
    winner: str,
    metrics: dict[str, dict],
) -> None:
    """Insert-or-update the `forecast_engine_choices` row for (business, bucket).

    Manual pins are respected: when an existing row has ``source='manual'`` we
    refresh ``metrics_json`` and ``last_evaluated_at`` (so the leaderboard
    still shows current candidate WAPE numbers) but leave ``chosen_engine``
    and ``source`` untouched. Users have to explicitly re-pin or clear the
    override for the evaluator's winner to take effect again.
    """
    now = utcnow()
    existing = db.scalar(
        select(ForecastEngineChoice).where(
            ForecastEngineChoice.business_id == business_id,
            ForecastEngineChoice.horizon_bucket == cast(str, bucket),
        )
    )
    if existing is not None and existing.source == "manual":
        existing.metrics_json = metrics
        existing.last_evaluated_at = now
        return

    stmt = (
        pg_insert(ForecastEngineChoice)
        .values(
            id=uuid.uuid4(),
            business_id=business_id,
            horizon_bucket=cast(str, bucket),
            chosen_engine=winner,
            source="rolling_backtest",
            last_evaluated_at=now,
            metrics_json=metrics,
        )
        .on_conflict_do_update(
            constraint="uq_engine_choice_biz_bucket",
            set_={
                "chosen_engine": winner,
                "source": "rolling_backtest",
                "last_evaluated_at": now,
                "metrics_json": metrics,
            },
        )
    )
    db.execute(stmt)
