from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.shared.db_types import FlexibleJSON, FlexibleUUID
from app.shared.timestamps import utcnow


class SalesObservation(Base):
    __tablename__ = "sales_observations"
    __table_args__ = (
        UniqueConstraint("business_id", "location_id", "item_id", "date", name="uq_sales_obs"),
    )

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    units_sold: Mapped[float] = mapped_column(Float, nullable=False)
    revenue: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)
    external_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class ForecastJob(Base):
    __tablename__ = "forecast_jobs"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    # Logical engine name (chronos | lightgbm | seasonal_naive | test_mock).
    # Captured at job-creation time so it survives even if the global default flips.
    engine: Mapped[str | None] = mapped_column(String(50), nullable=True)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    forecast_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    forecast_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    location_ids: Mapped[list | None] = mapped_column(FlexibleJSON, nullable=True)
    item_ids: Mapped[list | None] = mapped_column(FlexibleJSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list] = relationship("ForecastResult", back_populates="job", lazy="noload")


class ForecastResult(Base):
    __tablename__ = "forecast_results"
    __table_args__ = (
        UniqueConstraint(
            "forecast_job_id", "location_id", "item_id", "date", name="uq_forecast_result"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    forecast_job_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("forecast_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    predicted_units_low: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_units_expected: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_units_high: Mapped[float] = mapped_column(Float, nullable=False)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    job: Mapped[ForecastJob] = relationship("ForecastJob", back_populates="results")


class BacktestJob(Base):
    __tablename__ = "backtest_jobs"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    holdout_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    engine: Mapped[str | None] = mapped_column(String(50), nullable=True)
    model_id: Mapped[str] = mapped_column(String(100), nullable=False)
    location_ids: Mapped[list | None] = mapped_column(FlexibleJSON, nullable=True)
    item_ids: Mapped[list | None] = mapped_column(FlexibleJSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # True when this backtest was created automatically by the engine evaluator;
    # the user-facing list endpoint filters these out by default.
    is_evaluation: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default="false"
    )
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    results: Mapped[list] = relationship("BacktestResult", back_populates="job", lazy="noload")
    metrics: Mapped[list] = relationship("BacktestMetric", back_populates="job", lazy="noload")


class BacktestResult(Base):
    __tablename__ = "backtest_results"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    backtest_job_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("backtest_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("locations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    actual_units: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_units_low: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_units_expected: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_units_high: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    job: Mapped[BacktestJob] = relationship("BacktestJob", back_populates="results")


class BacktestMetric(Base):
    __tablename__ = "backtest_metrics"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    backtest_job_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("backtest_jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(), ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(FlexibleUUID(), nullable=True)
    item_id: Mapped[uuid.UUID | None] = mapped_column(FlexibleUUID(), nullable=True)
    scope: Mapped[str] = mapped_column(String(20), default="overall", nullable=False)
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_error: Mapped[float | None] = mapped_column(Float, nullable=True)
    wape: Mapped[float | None] = mapped_column(Float, nullable=True)
    bias_direction: Mapped[str | None] = mapped_column(String(30), nullable=True)
    n_observations: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    job: Mapped[BacktestJob] = relationship("BacktestJob", back_populates="metrics")


class TrainedModel(Base):
    """
    Registry of trained, persisted model artifacts stored in object storage.

    One business can have multiple versions of a given `model_kind`, but at
    most one row per (business_id, model_kind) is `is_active=True` at a time —
    that's the version the engine loads at inference. Older rows stay around
    for audit / rollback.

    `metrics_json` captures the holdout WAPE/MAE/RMSE at training time, and
    `baseline_wape` is denormalized so the drift detector can compare cheaply
    without parsing JSON.
    """

    __tablename__ = "trained_models"

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "lightgbm" today; "chronos_lora" is reserved for the future LoRA path.
    model_kind: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # Human-friendly version (sortable timestamp string) for display.
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    # s3://{bucket}/{model_kind}/{business_id}/{id}.{ext}
    storage_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    training_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    training_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    # Denormalized for fast drift comparisons; mirrors the "overall" key inside metrics_json.
    baseline_wape: Mapped[float | None] = mapped_column(Float, nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(FlexibleJSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, server_default="true", index=True
    )


class ForecastEngineChoice(Base):
    """
    The winning engine for a (business, horizon_bucket) pair, written by the
    rolling backtest evaluator. Falls back to a vertical-based default when
    no row exists for a business yet.
    """

    __tablename__ = "forecast_engine_choices"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "horizon_bucket", name="uq_engine_choice_biz_bucket"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(FlexibleUUID(), primary_key=True, default=uuid.uuid4)
    business_id: Mapped[uuid.UUID] = mapped_column(
        FlexibleUUID(),
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # "short" (<= 7d), "medium" (8-14d), "long" (15-30d).
    horizon_bucket: Mapped[str] = mapped_column(String(20), nullable=False)
    chosen_engine: Mapped[str] = mapped_column(String(50), nullable=False)
    # "rolling_backtest" | "cold_start" | "manual"
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    last_evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    # {engine_name: {mae, rmse, wape, mean_error, n_observations}}
    metrics_json: Mapped[dict | None] = mapped_column(FlexibleJSON, nullable=True)
