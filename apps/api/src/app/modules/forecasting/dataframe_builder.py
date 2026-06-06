from __future__ import annotations

import uuid
from datetime import date, timedelta

import pandas as pd

from app.exceptions import InsufficientDataError, MissingCovariateError
from app.modules.forecasting.repository import CovariateRepository, SalesObservationRepository

REQUIRED_WEATHER_COVARIATES = [
    "temp_high_c",
    "temp_low_c",
    "precipitation_mm",
    "snowfall_mm",
]
REQUIRED_CALENDAR_COVARIATES = ["is_weekend", "is_holiday"]
REQUIRED_PROMOTION_COVARIATES = ["promotion_active", "discount_pct"]

ALL_CONTEXT_COVARIATES = (
    REQUIRED_WEATHER_COVARIATES + REQUIRED_CALENDAR_COVARIATES + REQUIRED_PROMOTION_COVARIATES
)


def build_context_dataframe(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    item_id: uuid.UUID,
    end_date: date,
    sales_repo: SalesObservationRepository,
    cov_repo: CovariateRepository,
    min_history_days: int = 30,
) -> pd.DataFrame:
    """Build historical context DataFrame for a single series."""
    observations = sales_repo.get_history_for_series(
        business_id=business_id,
        location_id=location_id,
        item_id=item_id,
        end_date=end_date,
        min_days=min_history_days,
    )

    if len(observations) < min_history_days:
        raise InsufficientDataError(
            f"Series {business_id}__{location_id}__{item_id} has only "
            f"{len(observations)} sales days (minimum: {min_history_days}).",
            details={
                "location_id": str(location_id),
                "item_id": str(item_id),
                "available_days": len(observations),
                "required_days": min_history_days,
            },
        )

    all_dates = sorted({obs.date for obs in observations})
    start_date = all_dates[0]

    cov_rows = cov_repo.get_for_location_range(
        business_id=business_id,
        location_id=location_id,
        start_date=start_date,
        end_date=end_date,
        kinds=ALL_CONTEXT_COVARIATES,
    )
    cov_by_date_kind: dict[tuple[date, str], float] = {}
    for cov in cov_rows:
        val = (
            cov.float_value
            if cov.float_value is not None
            else (
                float(cov.int_value)
                if cov.int_value is not None
                else (1.0 if cov.bool_value else 0.0)
            )
        )
        cov_by_date_kind[(cov.date, cov.kind)] = val

    series_id = f"{business_id}__{location_id}__{item_id}"
    rows = []
    for obs in observations:
        row: dict = {
            "series_id": series_id,
            "date": obs.date,
            "units_sold": obs.units_sold,
        }
        for kind in ALL_CONTEXT_COVARIATES:
            default = 0.0
            row[kind] = cov_by_date_kind.get((obs.date, kind), default)
        rows.append(row)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def build_future_dataframe(
    business_id: uuid.UUID,
    location_id: uuid.UUID,
    item_id: uuid.UUID,
    start_date: date,
    horizon_days: int,
    cov_repo: CovariateRepository,
) -> pd.DataFrame:
    """Build future covariate DataFrame for a single series."""
    end_date = start_date + timedelta(days=horizon_days - 1)

    cov_rows = cov_repo.get_for_location_range(
        business_id=business_id,
        location_id=location_id,
        start_date=start_date,
        end_date=end_date,
        kinds=ALL_CONTEXT_COVARIATES,
    )
    cov_by_date_kind: dict[tuple[date, str], float] = {}
    for cov in cov_rows:
        val = (
            cov.float_value
            if cov.float_value is not None
            else (
                float(cov.int_value)
                if cov.int_value is not None
                else (1.0 if cov.bool_value else 0.0)
            )
        )
        cov_by_date_kind[(cov.date, cov.kind)] = val

    missing_weather: list[str] = []
    for d_offset in range(horizon_days):
        d = start_date + timedelta(days=d_offset)
        for kind in REQUIRED_WEATHER_COVARIATES:
            if (d, kind) not in cov_by_date_kind:
                missing_weather.append(f"{d} {kind}")

    if missing_weather:
        raise MissingCovariateError(
            f"Missing weather covariates for location {location_id}. "
            f"First missing: {missing_weather[0]}",
            details={
                "location_id": str(location_id),
                "missing": missing_weather[:10],
            },
        )

    series_id = f"{business_id}__{location_id}__{item_id}"
    rows = []
    for d_offset in range(horizon_days):
        d = start_date + timedelta(days=d_offset)
        row: dict = {"series_id": series_id, "date": d}
        for kind in ALL_CONTEXT_COVARIATES:
            default = 0.0
            row[kind] = cov_by_date_kind.get((d, kind), default)
        rows.append(row)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)
