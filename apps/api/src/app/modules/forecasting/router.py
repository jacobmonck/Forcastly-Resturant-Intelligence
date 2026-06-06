from __future__ import annotations

import csv
import io
import uuid
from collections.abc import Iterator

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.forecasting.schemas import (
    BacktestJobCreate,
    BacktestJobOut,
    BacktestMetricOut,
    BacktestResultOut,
    CovariateBulkUpsertRequest,
    CovariateBulkUpsertResponse,
    CovariateOut,
    EngineChoiceIn,
    EngineEvaluationTriggerOut,
    ForecastEngineChoiceOut,
    ForecastJobCreate,
    ForecastJobOut,
    ForecastResultOut,
    ModelTrainingTriggerIn,
    ModelTrainingTriggerOut,
    SalesBulkUpsertRequest,
    SalesBulkUpsertResponse,
    SalesObservationOut,
    TrainedModelOut,
)
from app.modules.forecasting.service import BacktestService, ForecastService
from app.modules.jobs.queue import (
    enqueue_backtest_job,
    enqueue_engine_evaluation,
    enqueue_forecast_job,
    enqueue_model_training,
)
from app.shared.pagination import PaginatedResponse, PaginationParams

router = APIRouter(tags=["forecasting"])


# ── Sales observations ─────────────────────────────────────────────────────────


@router.post(
    "/businesses/{business_id}/sales-observations:bulk-upsert",
    response_model=SalesBulkUpsertResponse,
)
def bulk_upsert_sales(
    business_id: uuid.UUID,
    payload: SalesBulkUpsertRequest,
    db: Session = Depends(get_db),
) -> SalesBulkUpsertResponse:
    from app.modules.forecasting.sales_service import SalesService

    svc = SalesService(db)
    result = svc.bulk_upsert(business_id, payload)
    db.commit()
    return result


@router.get(
    "/businesses/{business_id}/sales-observations",
    response_model=PaginatedResponse[SalesObservationOut],
)
def list_sales(
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> PaginatedResponse[SalesObservationOut]:
    from app.modules.forecasting.repository import SalesObservationRepository

    repo = SalesObservationRepository(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = repo.list_by_business(
        business_id,
        location_id=location_id,
        item_id=item_id,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[SalesObservationOut].create(
        items=[SalesObservationOut.model_validate(o) for o in items],
        total=total,
        params=params,
    )


# ── Covariates ────────────────────────────────────────────────────────────────


@router.post(
    "/businesses/{business_id}/covariates:bulk-upsert",
    response_model=CovariateBulkUpsertResponse,
)
def bulk_upsert_covariates(
    business_id: uuid.UUID,
    payload: CovariateBulkUpsertRequest,
    db: Session = Depends(get_db),
) -> CovariateBulkUpsertResponse:
    from app.modules.forecasting.covariate_service import CovariateService

    svc = CovariateService(db)
    result = svc.bulk_upsert(business_id, payload)
    db.commit()
    return result


@router.get(
    "/businesses/{business_id}/covariates",
    response_model=PaginatedResponse[CovariateOut],
)
def list_covariates(
    business_id: uuid.UUID,
    location_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CovariateOut]:
    from app.modules.forecasting.repository import CovariateRepository

    repo = CovariateRepository(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = repo.list_by_business(
        business_id,
        location_id=location_id,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[CovariateOut].create(
        items=[CovariateOut.model_validate(o) for o in items],
        total=total,
        params=params,
    )


# ── Forecast jobs ─────────────────────────────────────────────────────────────


@router.post(
    "/businesses/{business_id}/forecast-jobs",
    response_model=ForecastJobOut,
    status_code=202,
)
def create_forecast_job(
    business_id: uuid.UUID,
    payload: ForecastJobCreate,
    db: Session = Depends(get_db),
) -> ForecastJobOut:
    svc = ForecastService(db)
    job = svc.create_job(business_id, payload)
    enqueue_forecast_job(str(job.id))
    return ForecastJobOut.model_validate(job)


@router.get(
    "/businesses/{business_id}/forecast-jobs",
    response_model=PaginatedResponse[ForecastJobOut],
)
def list_forecast_jobs(
    business_id: uuid.UUID,
    status: str | None = Query(None, description="Filter by job status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ForecastJobOut]:
    svc = ForecastService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_jobs(
        business_id, status=status, offset=params.offset, limit=params.limit
    )
    return PaginatedResponse[ForecastJobOut].create(
        items=[ForecastJobOut.model_validate(j) for j in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/forecast-jobs/{forecast_job_id}",
    response_model=ForecastJobOut,
)
def get_forecast_job(
    business_id: uuid.UUID,
    forecast_job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ForecastJobOut:
    svc = ForecastService(db)
    return ForecastJobOut.model_validate(svc.get_job(forecast_job_id, business_id))


@router.get(
    "/businesses/{business_id}/forecast-jobs/{forecast_job_id}/results",
    response_model=PaginatedResponse[ForecastResultOut],
)
def get_forecast_results(
    business_id: uuid.UUID,
    forecast_job_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ForecastResultOut]:
    svc = ForecastService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.get_results(
        forecast_job_id, business_id, offset=params.offset, limit=params.limit
    )
    return PaginatedResponse[ForecastResultOut].create(
        items=[ForecastResultOut.model_validate(r) for r in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/forecast-jobs/{forecast_job_id}/results.csv",
    response_class=StreamingResponse,
)
def export_forecast_results_csv(
    business_id: uuid.UUID,
    forecast_job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    svc = ForecastService(db)
    # Confirm the job exists and belongs to this business before streaming.
    svc.get_job(forecast_job_id, business_id)
    # Page through results so very large jobs don't load entirely into memory.
    page_size = 1000

    def row_iter() -> Iterator[str]:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "date",
                "location_id",
                "item_id",
                "predicted_units_low",
                "predicted_units_expected",
                "predicted_units_high",
                "model_id",
            ]
        )
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)

        offset = 0
        while True:
            items, total = svc.get_results(
                forecast_job_id, business_id, offset=offset, limit=page_size
            )
            if not items:
                break
            for r in items:
                writer.writerow(
                    [
                        r.date.isoformat(),
                        str(r.location_id),
                        str(r.item_id),
                        r.predicted_units_low,
                        r.predicted_units_expected,
                        r.predicted_units_high,
                        r.model_id,
                    ]
                )
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
            offset += page_size
            if offset >= total:
                break

    filename = f"forecast-{forecast_job_id}.csv"
    return StreamingResponse(
        row_iter(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Backtest jobs ──────────────────────────────────────────────────────────────


@router.post(
    "/businesses/{business_id}/backtest-jobs",
    response_model=BacktestJobOut,
    status_code=202,
)
def create_backtest_job(
    business_id: uuid.UUID,
    payload: BacktestJobCreate,
    db: Session = Depends(get_db),
) -> BacktestJobOut:
    svc = BacktestService(db)
    job = svc.create_job(business_id, payload)
    enqueue_backtest_job(str(job.id))
    return BacktestJobOut.model_validate(job)


@router.get(
    "/businesses/{business_id}/backtest-jobs",
    response_model=PaginatedResponse[BacktestJobOut],
)
def list_backtest_jobs(
    business_id: uuid.UUID,
    status: str | None = Query(None, description="Filter by job status"),
    include_evaluation: bool = Query(
        False,
        description="Include internal evaluator backtests (hidden by default).",
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> PaginatedResponse[BacktestJobOut]:
    svc = BacktestService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.list_jobs(
        business_id,
        status=status,
        include_evaluation=include_evaluation,
        offset=params.offset,
        limit=params.limit,
    )
    return PaginatedResponse[BacktestJobOut].create(
        items=[BacktestJobOut.model_validate(j) for j in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/backtest-jobs/{backtest_job_id}",
    response_model=BacktestJobOut,
)
def get_backtest_job(
    business_id: uuid.UUID,
    backtest_job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> BacktestJobOut:
    svc = BacktestService(db)
    return BacktestJobOut.model_validate(svc.get_job(backtest_job_id, business_id))


@router.get(
    "/businesses/{business_id}/backtest-jobs/{backtest_job_id}/results",
    response_model=PaginatedResponse[BacktestResultOut],
)
def get_backtest_results(
    business_id: uuid.UUID,
    backtest_job_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> PaginatedResponse[BacktestResultOut]:
    svc = BacktestService(db)
    params = PaginationParams(page=page, page_size=page_size)
    items, total = svc.get_results(
        backtest_job_id, business_id, offset=params.offset, limit=params.limit
    )
    return PaginatedResponse[BacktestResultOut].create(
        items=[BacktestResultOut.model_validate(r) for r in items],
        total=total,
        params=params,
    )


@router.get(
    "/businesses/{business_id}/backtest-jobs/{backtest_job_id}/metrics",
    response_model=list[BacktestMetricOut],
)
def get_backtest_metrics(
    business_id: uuid.UUID,
    backtest_job_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[BacktestMetricOut]:
    svc = BacktestService(db)
    metrics = svc.get_metrics(backtest_job_id, business_id)
    return [BacktestMetricOut.model_validate(m) for m in metrics]


# ── Forecast engine selection (champion/challenger) ───────────────────────────


@router.post(
    "/businesses/{business_id}/forecast-engine/evaluate",
    response_model=EngineEvaluationTriggerOut,
    status_code=202,
)
def trigger_engine_evaluation(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> EngineEvaluationTriggerOut:
    """Kick off a rolling backtest that races all candidate engines for this business.

    Runs asynchronously on the worker. Each candidate produces a hidden
    `is_evaluation=True` backtest job; the winner per horizon bucket is
    written to `forecast_engine_choices` and applied to future forecasts.
    """
    from app.modules.businesses.service import BusinessService

    BusinessService(db).get(business_id)  # 404 if missing
    enqueue_engine_evaluation(str(business_id))
    return EngineEvaluationTriggerOut(
        business_id=business_id,
        status="queued",
        message="Engine evaluation queued — results land in the leaderboard once complete.",
    )


@router.post(
    "/businesses/{business_id}/forecast-engine/choice",
    response_model=ForecastEngineChoiceOut,
)
def set_engine_choice(
    business_id: uuid.UUID,
    payload: EngineChoiceIn,
    db: Session = Depends(get_db),
) -> ForecastEngineChoiceOut:
    """Manually pin an engine for a horizon bucket.

    Writes `source='manual'` so rolling-backtest updates don't overwrite the
    choice until the user explicitly re-evaluates or pins a different engine.
    """
    from sqlalchemy import select

    from app.modules.businesses.service import BusinessService
    from app.modules.forecasting.models import ForecastEngineChoice
    from app.shared.timestamps import utcnow

    BusinessService(db).get(business_id)

    row = db.scalars(
        select(ForecastEngineChoice)
        .where(ForecastEngineChoice.business_id == business_id)
        .where(ForecastEngineChoice.horizon_bucket == payload.horizon_bucket)
    ).first()

    if row is None:
        row = ForecastEngineChoice(
            id=uuid.uuid4(),
            business_id=business_id,
            horizon_bucket=payload.horizon_bucket,
            chosen_engine=payload.chosen_engine,
            source="manual",
            last_evaluated_at=utcnow(),
        )
        db.add(row)
    else:
        row.chosen_engine = payload.chosen_engine
        row.source = "manual"
        row.last_evaluated_at = utcnow()

    db.commit()
    db.refresh(row)
    return ForecastEngineChoiceOut.model_validate(row)


@router.get(
    "/businesses/{business_id}/forecast-engine/leaderboard",
    response_model=list[ForecastEngineChoiceOut],
)
def get_engine_leaderboard(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ForecastEngineChoiceOut]:
    """Current champion engine per horizon bucket, plus metrics for all candidates."""
    from sqlalchemy import select

    from app.modules.businesses.service import BusinessService
    from app.modules.forecasting.models import ForecastEngineChoice

    BusinessService(db).get(business_id)  # 404 if missing
    rows = db.scalars(
        select(ForecastEngineChoice)
        .where(ForecastEngineChoice.business_id == business_id)
        .order_by(ForecastEngineChoice.horizon_bucket.asc())
    ).all()
    return [ForecastEngineChoiceOut.model_validate(r) for r in rows]


# ── Per-business trained-model registry ───────────────────────────────────


@router.get(
    "/businesses/{business_id}/models",
    response_model=list[TrainedModelOut],
)
def list_trained_models(
    business_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[TrainedModelOut]:
    """All persisted model versions for this business (newest first)."""
    from app.modules.businesses.service import BusinessService
    from app.modules.forecasting import model_registry

    BusinessService(db).get(business_id)
    rows = model_registry.list_for_business(business_id, db)
    return [TrainedModelOut.model_validate(r) for r in rows]


@router.post(
    "/businesses/{business_id}/models/retrain",
    response_model=ModelTrainingTriggerOut,
    status_code=202,
)
def trigger_model_retrain(
    business_id: uuid.UUID,
    payload: ModelTrainingTriggerIn | None = None,
    db: Session = Depends(get_db),
) -> ModelTrainingTriggerOut:
    """Queue a fine-tune for this business's persisted model.

    The worker trains a fresh per-series LightGBM bundle on the tenant's full
    history, uploads it to object storage, and writes a `trained_models` row
    that becomes the active version for future forecasts.
    """
    from app.modules.businesses.service import BusinessService

    BusinessService(db).get(business_id)
    kind = (payload.model_kind if payload else "lightgbm").lower().strip()
    if kind != "lightgbm":
        # Reserved for chronos_lora once the LoRA pipeline lands.
        raise ValueError(f"Unsupported model_kind: {kind!r}")
    enqueue_model_training(str(business_id), kind)
    return ModelTrainingTriggerOut(
        business_id=business_id,
        model_kind=kind,
        status="queued",
        message="Model retraining queued — registry updates once the worker finishes.",
    )
