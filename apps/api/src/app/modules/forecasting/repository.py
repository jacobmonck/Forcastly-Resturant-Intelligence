from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.modules.forecasting.models import (
    BacktestJob,
    BacktestMetric,
    BacktestResult,
    ForecastJob,
    ForecastResult,
    SalesObservation,
)
from app.modules.weather.models import CovariateObservation


class SalesObservationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_batch(self, rows: list[dict]) -> tuple[int, int]:
        if not rows:
            return 0, 0
        created = updated = 0
        for row in rows:
            stmt = (
                pg_insert(SalesObservation)
                .values(**row)
                .on_conflict_do_update(
                    constraint="uq_sales_obs",
                    set_={
                        "units_sold": row["units_sold"],
                        "revenue": row.get("revenue"),
                        "source": row.get("source", "manual"),
                        "updated_at": row.get("updated_at"),
                    },
                )
            )
            result = self.db.execute(stmt)
            if result.rowcount == 1:
                created += 1
            else:
                updated += 1
        return created, updated

    def list_by_business(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        item_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list[SalesObservation], int]:
        stmt = select(SalesObservation).where(SalesObservation.business_id == business_id)
        if location_id:
            stmt = stmt.where(SalesObservation.location_id == location_id)
        if item_id:
            stmt = stmt.where(SalesObservation.item_id == item_id)
        if start_date:
            stmt = stmt.where(SalesObservation.date >= start_date)
        if end_date:
            stmt = stmt.where(SalesObservation.date <= end_date)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = self.db.scalar(count_stmt) or 0
        stmt = stmt.order_by(SalesObservation.date.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), total

    def get_history_for_series(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        item_id: uuid.UUID,
        end_date: date,
        min_days: int = 30,
    ) -> list[SalesObservation]:
        stmt = (
            select(SalesObservation)
            .where(
                SalesObservation.business_id == business_id,
                SalesObservation.location_id == location_id,
                SalesObservation.item_id == item_id,
                SalesObservation.date <= end_date,
            )
            .order_by(SalesObservation.date.asc())
        )
        return list(self.db.scalars(stmt).all())


class CovariateRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_batch(self, rows: list[dict]) -> tuple[int, int]:
        if not rows:
            return 0, 0
        created = updated = 0
        for row in rows:
            stmt = (
                pg_insert(CovariateObservation)
                .values(**row)
                .on_conflict_do_update(
                    constraint="uq_covariate_obs",
                    set_={
                        "float_value": row.get("float_value"),
                        "int_value": row.get("int_value"),
                        "bool_value": row.get("bool_value"),
                        "source": row.get("source"),
                        "updated_at": row.get("updated_at"),
                    },
                )
            )
            result = self.db.execute(stmt)
            if result.rowcount == 1:
                created += 1
            else:
                updated += 1
        return created, updated

    def get_for_location_range(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID,
        start_date: date,
        end_date: date,
        kinds: list[str] | None = None,
    ) -> list[CovariateObservation]:
        stmt = select(CovariateObservation).where(
            CovariateObservation.business_id == business_id,
            CovariateObservation.location_id == location_id,
            CovariateObservation.date >= start_date,
            CovariateObservation.date <= end_date,
        )
        if kinds:
            stmt = stmt.where(CovariateObservation.kind.in_(kinds))
        return list(self.db.scalars(stmt).all())

    def list_by_business(
        self,
        business_id: uuid.UUID,
        location_id: uuid.UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list[CovariateObservation], int]:
        stmt = select(CovariateObservation).where(CovariateObservation.business_id == business_id)
        if location_id:
            stmt = stmt.where(CovariateObservation.location_id == location_id)
        if start_date:
            stmt = stmt.where(CovariateObservation.date >= start_date)
        if end_date:
            stmt = stmt.where(CovariateObservation.date <= end_date)
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = self.db.scalar(count_stmt) or 0
        stmt = stmt.order_by(CovariateObservation.date.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), total


class ForecastJobRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, job: ForecastJob) -> ForecastJob:
        self.db.add(job)
        self.db.flush()
        self.db.refresh(job)
        return job

    def get_by_id(self, job_id: uuid.UUID, business_id: uuid.UUID) -> ForecastJob | None:
        stmt = select(ForecastJob).where(
            ForecastJob.id == job_id, ForecastJob.business_id == business_id
        )
        return self.db.scalar(stmt)

    def list_by_business(
        self,
        business_id: uuid.UUID,
        status: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[ForecastJob], int]:
        stmt = select(ForecastJob).where(ForecastJob.business_id == business_id)
        if status:
            stmt = stmt.where(ForecastJob.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(ForecastJob.queued_at.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), total

    def get_latest_completed(self, business_id: uuid.UUID) -> ForecastJob | None:
        stmt = (
            select(ForecastJob)
            .where(
                ForecastJob.business_id == business_id,
                ForecastJob.status == "completed",
            )
            .order_by(ForecastJob.completed_at.desc())
            .limit(1)
        )
        return self.db.scalar(stmt)

    def save(self, job: ForecastJob) -> ForecastJob:
        self.db.flush()
        self.db.refresh(job)
        return job

    def bulk_insert_results(self, rows: list[dict]) -> None:
        if rows:
            self.db.execute(pg_insert(ForecastResult), rows)

    def delete_results_for_job(self, job_id: uuid.UUID) -> None:
        self.db.execute(delete(ForecastResult).where(ForecastResult.forecast_job_id == job_id))

    def list_results(
        self,
        job_id: uuid.UUID,
        business_id: uuid.UUID,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list[ForecastResult], int]:
        stmt = select(ForecastResult).where(
            ForecastResult.forecast_job_id == job_id,
            ForecastResult.business_id == business_id,
        )
        count = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(ForecastResult.date.asc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), count


class BacktestJobRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, job: BacktestJob) -> BacktestJob:
        self.db.add(job)
        self.db.flush()
        self.db.refresh(job)
        return job

    def get_by_id(self, job_id: uuid.UUID, business_id: uuid.UUID) -> BacktestJob | None:
        stmt = select(BacktestJob).where(
            BacktestJob.id == job_id, BacktestJob.business_id == business_id
        )
        return self.db.scalar(stmt)

    def list_by_business(
        self,
        business_id: uuid.UUID,
        status: str | None = None,
        include_evaluation: bool = False,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[BacktestJob], int]:
        stmt = select(BacktestJob).where(BacktestJob.business_id == business_id)
        if status:
            stmt = stmt.where(BacktestJob.status == status)
        if not include_evaluation:
            stmt = stmt.where(BacktestJob.is_evaluation.is_(False))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(BacktestJob.queued_at.desc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), total

    def save(self, job: BacktestJob) -> BacktestJob:
        self.db.flush()
        self.db.refresh(job)
        return job

    def bulk_insert_results(self, rows: list[dict]) -> None:
        if rows:
            self.db.execute(pg_insert(BacktestResult), rows)

    def bulk_insert_metrics(self, rows: list[dict]) -> None:
        if rows:
            self.db.execute(pg_insert(BacktestMetric), rows)

    def list_metrics(self, job_id: uuid.UUID, business_id: uuid.UUID) -> list[BacktestMetric]:
        stmt = select(BacktestMetric).where(
            BacktestMetric.backtest_job_id == job_id,
            BacktestMetric.business_id == business_id,
        )
        return list(self.db.scalars(stmt).all())

    def list_results(
        self,
        job_id: uuid.UUID,
        business_id: uuid.UUID,
        offset: int = 0,
        limit: int = 500,
    ) -> tuple[list[BacktestResult], int]:
        stmt = select(BacktestResult).where(
            BacktestResult.backtest_job_id == job_id,
            BacktestResult.business_id == business_id,
        )
        count = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt = stmt.order_by(BacktestResult.date.asc()).offset(offset).limit(limit)
        return list(self.db.scalars(stmt).all()), count
