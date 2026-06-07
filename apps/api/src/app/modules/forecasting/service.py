from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.exceptions import NotFoundError
from app.modules.forecasting.models import BacktestJob, ForecastJob
from app.modules.forecasting.repository import (
    BacktestJobRepository,
    ForecastJobRepository,
)
from app.modules.forecasting.schemas import BacktestJobCreate, ForecastJobCreate


class ForecastService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.job_repo = ForecastJobRepository(db)
        self.settings = get_settings()

    def create_job(self, business_id: uuid.UUID, payload: ForecastJobCreate) -> ForecastJob:
        from app.modules.forecasting.engine import get_forecast_engine

        engine = get_forecast_engine()
        start_date = payload.forecast_start_date or date.today()
        end_date = start_date + timedelta(days=payload.horizon_days - 1)

        job = ForecastJob(
            business_id=business_id,
            status="queued",
            horizon_days=payload.horizon_days,
            engine="lightgbm",
            model_id=engine.model_id,
            forecast_start_date=start_date,
            forecast_end_date=end_date,
            location_ids=[str(lid) for lid in payload.location_ids]
            if payload.location_ids
            else None,
            item_ids=[str(iid) for iid in payload.item_ids] if payload.item_ids else None,
        )
        job = self.job_repo.create(job)
        self.db.commit()
        return job

    def get_job(self, job_id: uuid.UUID, business_id: uuid.UUID) -> ForecastJob:
        job = self.job_repo.get_by_id(job_id, business_id)
        if not job:
            raise NotFoundError(f"Forecast job {job_id} not found.")
        return job

    def get_results(
        self,
        job_id: uuid.UUID,
        business_id: uuid.UUID,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list, int]:
        return self.job_repo.list_results(job_id, business_id, offset=offset, limit=limit)

    def list_jobs(
        self,
        business_id: uuid.UUID,
        status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[ForecastJob], int]:
        return self.job_repo.list_by_business(
            business_id, status=status, offset=offset, limit=limit
        )


class BacktestService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.job_repo = BacktestJobRepository(db)
        self.settings = get_settings()

    def create_job(
        self,
        business_id: uuid.UUID,
        payload: BacktestJobCreate,
        engine_override: str | None = None,
        is_evaluation: bool = False,
    ) -> BacktestJob:
        """Create a backtest job using LightGBM."""
        from app.modules.forecasting.engine import get_forecast_engine

        engine = get_forecast_engine()
        job = BacktestJob(
            business_id=business_id,
            status="queued",
            holdout_days=payload.holdout_days,
            engine="lightgbm",
            model_id=engine.model_id,
            is_evaluation=is_evaluation,
            location_ids=[str(lid) for lid in payload.location_ids]
            if payload.location_ids
            else None,
            item_ids=[str(iid) for iid in payload.item_ids] if payload.item_ids else None,
        )
        job = self.job_repo.create(job)
        self.db.commit()
        return job

    def get_job(self, job_id: uuid.UUID, business_id: uuid.UUID) -> BacktestJob:
        job = self.job_repo.get_by_id(job_id, business_id)
        if not job:
            raise NotFoundError(f"Backtest job {job_id} not found.")
        return job

    def get_metrics(self, job_id: uuid.UUID, business_id: uuid.UUID) -> list:
        return self.job_repo.list_metrics(job_id, business_id)

    def get_results(
        self,
        job_id: uuid.UUID,
        business_id: uuid.UUID,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list, int]:
        return self.job_repo.list_results(job_id, business_id, offset=offset, limit=limit)

    def list_jobs(
        self,
        business_id: uuid.UUID,
        status: str | None = None,
        include_evaluation: bool = False,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[BacktestJob], int]:
        return self.job_repo.list_by_business(
            business_id,
            status=status,
            include_evaluation=include_evaluation,
            offset=offset,
            limit=limit,
        )
