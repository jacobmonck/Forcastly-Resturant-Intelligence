from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.database import get_session_factory
from app.modules.forecasting.engine import get_forecast_engine
from app.modules.forecasting.engine.output_formatter import normalize_forecast_output
from app.modules.forecasting.models import BacktestJob, ForecastJob
from app.modules.forecasting.repository import (
    BacktestJobRepository,
    CovariateRepository,
    ForecastJobRepository,
    SalesObservationRepository,
)
from app.modules.items.repository import ItemRepository
from app.modules.jobs.service import AuditLogService, NotificationService
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)


def run_forecast_job(job_id: str) -> None:
    """Main forecast worker task. Runs full Chronos-2 pipeline for a forecast job."""
    factory = get_session_factory()
    with factory() as db:
        job = _find_job_without_biz(db, job_id)
        if job is None:
            logger.error("Forecast job %s not found.", job_id)
            return

        job.status = "running"
        job.started_at = utcnow()
        db.commit()

        try:
            _execute_forecast(db, job)
            job.status = "completed"
            job.completed_at = utcnow()
            db.commit()
            logger.info("Forecast job %s completed.", job_id)
        except Exception as exc:
            logger.exception("Forecast job %s failed: %s", job_id, exc)
            job.status = "failed"
            job.error_message = str(exc)[:2000]
            job.completed_at = utcnow()

            notif_svc = NotificationService(db)
            notif_svc.create(
                business_id=job.business_id,
                kind="forecast_failed",
                title="Forecast job failed",
                body=str(exc)[:500],
                reference_type="forecast_job",
                reference_id=str(job.id),
            )

            audit_svc = AuditLogService(db)
            audit_svc.log(
                action="forecast_job_failed",
                business_id=job.business_id,
                resource_type="forecast_job",
                resource_id=str(job.id),
                details={"error": str(exc)[:500]},
            )
            db.commit()


def _find_job_without_biz(db: Session, job_id: str) -> ForecastJob | None:
    from sqlalchemy import select

    stmt = select(ForecastJob).where(ForecastJob.id == uuid.UUID(job_id))
    return db.scalar(stmt)


def _find_backtest_without_biz(db: Session, job_id: str) -> BacktestJob | None:
    from sqlalchemy import select

    stmt = select(BacktestJob).where(BacktestJob.id == uuid.UUID(job_id))
    return db.scalar(stmt)


def _execute_forecast(db: Session, job: ForecastJob) -> None:
    import pandas as pd

    from app.config import get_settings

    settings = get_settings()
    # job.engine is set at creation time by engine_selector.pick_engine_for.
    # Fall back to the global default for legacy jobs created before that field existed.
    # Passing business_id + db lets engines (currently LightGBM) load a persisted
    # per-business bundle from the model registry instead of training from scratch.
    engine = get_forecast_engine(name=job.engine, business_id=job.business_id, db=db)

    sales_repo = SalesObservationRepository(db)
    cov_repo = CovariateRepository(db)
    item_repo = ItemRepository(db)
    job_repo = ForecastJobRepository(db)

    series = item_repo.list_forecastable_series(
        business_id=job.business_id,
        location_ids=[uuid.UUID(lid) for lid in job.location_ids] if job.location_ids else None,
        item_ids=[uuid.UUID(iid) for iid in job.item_ids] if job.item_ids else None,
    )

    if not series:
        raise ValueError("No forecastable series found for the given filters.")

    from app.modules.forecasting.dataframe_builder import (
        build_context_dataframe,
        build_future_dataframe,
    )

    context_frames = []
    future_frames = []
    forecast_start = job.forecast_start_date or date.today()

    for il in series:
        try:
            ctx_df = build_context_dataframe(
                business_id=job.business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=forecast_start - timedelta(days=1),
                sales_repo=sales_repo,
                cov_repo=cov_repo,
                min_history_days=settings.min_history_days,
            )
            fut_df = build_future_dataframe(
                business_id=job.business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                start_date=forecast_start,
                horizon_days=job.horizon_days,
                cov_repo=cov_repo,
            )
            context_frames.append(ctx_df)
            future_frames.append(fut_df)
        except Exception as e:
            logger.warning(
                "Skipping series %s__%s__%s: %s",
                job.business_id,
                il.location_id,
                il.item_id,
                e,
            )

    if not context_frames:
        raise ValueError("All series failed data validation — no forecasts produced.")

    context_df = pd.concat(context_frames, ignore_index=True)
    future_df = pd.concat(future_frames, ignore_index=True)

    raw_results = engine.predict(context_df, future_df, prediction_length=job.horizon_days)

    normalized = normalize_forecast_output(
        raw_df=raw_results,
        business_id=job.business_id,
        forecast_job_id=job.id,
        model_id=engine.model_id,
    )

    job_repo.delete_results_for_job(job.id)

    result_rows = normalized.to_dict(orient="records")
    for row in result_rows:
        row["business_id"] = uuid.UUID(str(row["business_id"]))
        row["location_id"] = uuid.UUID(str(row["location_id"]))
        row["item_id"] = uuid.UUID(str(row["item_id"]))
        row["forecast_job_id"] = uuid.UUID(str(row["forecast_job_id"]))
        row["id"] = uuid.UUID(str(row["id"]))
        if hasattr(row["date"], "date"):
            row["date"] = row["date"].date()
        row["created_at"] = utcnow()

    job_repo.bulk_insert_results(result_rows)

    audit_svc = AuditLogService(db)
    audit_svc.log(
        action="forecast_job_completed",
        business_id=job.business_id,
        resource_type="forecast_job",
        resource_id=str(job.id),
        details={"result_count": len(result_rows)},
    )


def run_backtest_job(job_id: str) -> None:
    """Run a backtesting job using holdout evaluation."""
    factory = get_session_factory()
    with factory() as db:
        job = _find_backtest_without_biz(db, job_id)
        if job is None:
            logger.error("Backtest job %s not found.", job_id)
            return

        job.status = "running"
        job.started_at = utcnow()
        db.commit()

        try:
            _execute_backtest(db, job)
            job.status = "completed"
            job.completed_at = utcnow()
            db.commit()
            logger.info("Backtest job %s completed.", job_id)
        except Exception as exc:
            logger.exception("Backtest job %s failed: %s", job_id, exc)
            job.status = "failed"
            job.error_message = str(exc)[:2000]
            job.completed_at = utcnow()

            notif_svc = NotificationService(db)
            notif_svc.create(
                business_id=job.business_id,
                kind="backtest_failed",
                title="Backtest job failed",
                body=str(exc)[:500],
                reference_type="backtest_job",
                reference_id=str(job.id),
            )
            db.commit()


def _execute_backtest(db: Session, job: BacktestJob) -> None:
    import uuid as uuid_mod

    from app.config import get_settings
    from app.modules.forecasting.dataframe_builder import (
        build_context_dataframe,
        build_future_dataframe,
    )
    from app.modules.forecasting.engine.metrics import compute_all_metrics
    from app.modules.forecasting.engine.output_formatter import normalize_forecast_output

    settings = get_settings()
    # Deliberately do NOT pass business_id/db here — backtests must train fresh
    # on the in-sample slice. If a persisted bundle trained on data that
    # overlaps the holdout window were used, WAPE would be wildly optimistic
    # (target leakage), which would in turn corrupt the engine evaluator's
    # champion/challenger comparison.
    engine = get_forecast_engine(name=job.engine)

    sales_repo = SalesObservationRepository(db)
    cov_repo = CovariateRepository(db)
    item_repo = ItemRepository(db)
    backtest_repo = BacktestJobRepository(db)

    series = item_repo.list_forecastable_series(
        business_id=job.business_id,
        location_ids=[uuid.UUID(lid) for lid in job.location_ids] if job.location_ids else None,
        item_ids=[uuid.UUID(iid) for iid in job.item_ids] if job.item_ids else None,
    )

    if not series:
        raise ValueError("No forecastable series found for backtest.")

    cutoff_date = date.today() - timedelta(days=job.holdout_days)
    holdout_start = cutoff_date + timedelta(days=1)
    holdout_end = date.today()

    all_actual: list[float] = []
    all_predicted: list[float] = []
    result_rows = []
    now = utcnow()

    for il in series:
        try:
            ctx_df = build_context_dataframe(
                business_id=job.business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=cutoff_date,
                sales_repo=sales_repo,
                cov_repo=cov_repo,
                min_history_days=settings.min_history_days,
            )
            fut_df = build_future_dataframe(
                business_id=job.business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                start_date=holdout_start,
                horizon_days=job.holdout_days,
                cov_repo=cov_repo,
            )
            raw = engine.predict(ctx_df, fut_df, prediction_length=job.holdout_days)
            normalized = normalize_forecast_output(raw, job.business_id, job.id, engine.model_id)

            actuals = sales_repo.get_history_for_series(
                business_id=job.business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=holdout_end,
                min_days=1,
            )
            actual_by_date = {
                obs.date: obs.units_sold for obs in actuals if obs.date >= holdout_start
            }

            for _, pred_row in normalized.iterrows():
                pred_date = pred_row["date"]
                if hasattr(pred_date, "date"):
                    pred_date = pred_date.date()
                actual_units = actual_by_date.get(pred_date)
                if actual_units is None:
                    continue

                all_actual.append(actual_units)
                all_predicted.append(float(pred_row["predicted_units_expected"]))
                result_rows.append(
                    {
                        "id": uuid_mod.uuid4(),
                        "backtest_job_id": job.id,
                        "business_id": uuid.UUID(str(pred_row["business_id"])),
                        "location_id": uuid.UUID(str(pred_row["location_id"])),
                        "item_id": uuid.UUID(str(pred_row["item_id"])),
                        "date": pred_date,
                        "actual_units": actual_units,
                        "predicted_units_low": float(pred_row["predicted_units_low"]),
                        "predicted_units_expected": float(pred_row["predicted_units_expected"]),
                        "predicted_units_high": float(pred_row["predicted_units_high"]),
                        "created_at": now,
                    }
                )
        except Exception as e:
            logger.warning("Backtest series error: %s", e)

    if result_rows:
        backtest_repo.bulk_insert_results(result_rows)

    if all_actual:
        overall = compute_all_metrics(all_actual, all_predicted)
        overall["id"] = uuid_mod.uuid4()
        overall["backtest_job_id"] = job.id
        overall["business_id"] = job.business_id
        overall["scope"] = "overall"
        overall["created_at"] = now
        backtest_repo.bulk_insert_metrics([overall])
