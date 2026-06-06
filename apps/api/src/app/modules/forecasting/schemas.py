from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class SalesObservationIn(BaseModel):
    location_id: uuid.UUID | None = None
    location_external_ref: str | None = None
    item_id: uuid.UUID | None = None
    item_external_ref: str | None = None
    date: date
    units_sold: float = Field(..., ge=0)
    revenue: float | None = None
    source: str = "manual"

    @field_validator("units_sold")
    @classmethod
    def non_negative(cls, v: float) -> float:
        if v < 0:
            raise ValueError("units_sold must be >= 0")
        return v


class SalesBulkUpsertRequest(BaseModel):
    observations: list[SalesObservationIn] = Field(..., min_length=1)


class SalesBulkUpsertResponse(BaseModel):
    created: int
    updated: int
    errors: list[str] = []


class SalesObservationOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID
    item_id: uuid.UUID
    date: date
    units_sold: float
    revenue: float | None
    source: str
    created_at: datetime
    updated_at: datetime


class CovariateIn(BaseModel):
    location_id: uuid.UUID
    date: date
    kind: str = Field(..., min_length=1, max_length=50)
    float_value: float | None = None
    int_value: int | None = None
    bool_value: bool | None = None
    source: str | None = None


class CovariateBulkUpsertRequest(BaseModel):
    observations: list[CovariateIn] = Field(..., min_length=1)


class CovariateBulkUpsertResponse(BaseModel):
    created: int
    updated: int


class CovariateOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID
    date: date
    kind: str
    float_value: float | None
    int_value: int | None
    bool_value: bool | None
    source: str | None
    created_at: datetime


class ForecastJobCreate(BaseModel):
    horizon_days: int = Field(default=7, ge=1, le=30)
    location_ids: list[uuid.UUID] | None = None
    item_ids: list[uuid.UUID] | None = None
    forecast_start_date: date | None = None


class ForecastJobOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    status: str
    horizon_days: int
    engine: str | None
    model_id: str
    forecast_start_date: date | None
    forecast_end_date: date | None
    error_message: str | None
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class ForecastResultOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    forecast_job_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID
    item_id: uuid.UUID
    date: date
    predicted_units_low: float
    predicted_units_expected: float
    predicted_units_high: float
    model_id: str
    created_at: datetime


class BacktestJobCreate(BaseModel):
    holdout_days: int = Field(default=7, ge=7, le=30)
    location_ids: list[uuid.UUID] | None = None
    item_ids: list[uuid.UUID] | None = None


class BacktestJobOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    status: str
    holdout_days: int
    engine: str | None
    model_id: str
    is_evaluation: bool
    error_message: str | None
    queued_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class ForecastEngineChoiceOut(BaseModel):
    """One row of the engine leaderboard — the active choice for a horizon bucket."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    horizon_bucket: str
    chosen_engine: str
    source: str
    last_evaluated_at: datetime
    metrics_json: dict | None


class EngineChoiceIn(BaseModel):
    """POST body for manually pinning an engine to a horizon bucket."""

    horizon_bucket: Literal["short", "medium", "long"]
    chosen_engine: str = Field(..., min_length=1, max_length=50)

    @field_validator("chosen_engine")
    @classmethod
    def valid_engine(cls, v: str) -> str:
        valid = {"chronos", "lightgbm", "seasonal_naive"}
        if v not in valid:
            raise ValueError(f"Must be one of: {', '.join(sorted(valid))}")
        return v


class EngineEvaluationTriggerOut(BaseModel):
    """Returned by POST /forecast-engine/evaluate — the evaluation runs async."""

    business_id: uuid.UUID
    status: str = "queued"
    message: str


class TrainedModelOut(BaseModel):
    """One row of the model registry. Mirrors the `trained_models` table."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    business_id: uuid.UUID
    model_kind: str
    version: str
    storage_uri: str
    training_start_date: date | None
    training_end_date: date | None
    trained_at: datetime
    baseline_wape: float | None
    metrics_json: dict | None
    is_active: bool


class ModelTrainingTriggerIn(BaseModel):
    """POST body for retrain — kind defaults to lightgbm (only one supported today)."""

    model_kind: str = Field(default="lightgbm", max_length=50)


class ModelTrainingTriggerOut(BaseModel):
    business_id: uuid.UUID
    model_kind: str
    status: str = "queued"
    message: str


class BacktestMetricOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    backtest_job_id: uuid.UUID
    scope: str
    location_id: uuid.UUID | None
    item_id: uuid.UUID | None
    mae: float | None
    rmse: float | None
    mean_error: float | None
    wape: float | None
    bias_direction: str | None
    n_observations: int


class BacktestResultOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    backtest_job_id: uuid.UUID
    business_id: uuid.UUID
    location_id: uuid.UUID
    item_id: uuid.UUID
    date: date
    actual_units: float
    predicted_units_low: float
    predicted_units_expected: float
    predicted_units_high: float
