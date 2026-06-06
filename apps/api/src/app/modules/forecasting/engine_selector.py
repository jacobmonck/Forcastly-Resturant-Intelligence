"""
Per-business forecast engine selection.

Lookup order for `pick_engine_for(business_id, horizon_days, db)`:

  1. `forecast_engine_choices` row for (business_id, horizon_bucket)
     — written by the rolling backtest evaluator.
  2. Per-vertical cold-start default (VERTICAL_DEFAULTS).
  3. Global `FORECAST_ENGINE` setting.

The bucketing is intentionally coarse — running the rolling backtest at three
horizon points (7/14/30) is enough to capture how engines fare at different
forecast distances without blowing up evaluation cost.
"""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.businesses.models import Business
from app.modules.forecasting.models import ForecastEngineChoice

HorizonBucket = Literal["short", "medium", "long"]

# Educated guesses to ship with. The rolling backtest overrides these once
# ~28 days of holdout data exist for a business; defaults only matter for
# brand-new tenants.
VERTICAL_DEFAULTS: dict[str, dict[HorizonBucket, str]] = {
    "coffee": {"short": "chronos", "medium": "chronos", "long": "chronos"},
    "smoothie": {"short": "lightgbm", "medium": "lightgbm", "long": "chronos"},
    "qsr": {"short": "chronos", "medium": "chronos", "long": "chronos"},
    "bakery": {"short": "chronos", "medium": "chronos", "long": "chronos"},
    "fine_dining": {"short": "seasonal_naive", "medium": "chronos", "long": "chronos"},
    "casual": {"short": "chronos", "medium": "chronos", "long": "chronos"},
    "other": {"short": "chronos", "medium": "chronos", "long": "chronos"},
}


def horizon_to_bucket(horizon_days: int) -> HorizonBucket:
    if horizon_days <= 7:
        return "short"
    if horizon_days <= 14:
        return "medium"
    return "long"


def pick_engine_for(business_id: uuid.UUID, horizon_days: int, db: Session) -> tuple[str, str]:
    """
    Returns (engine_name, source_tag) where source_tag is one of:
      'rolling_backtest' (chosen by evaluator),
      'cold_start_vertical' (default for the business's vertical),
      'cold_start_global' (no vertical → fall back to settings.forecast_engine).
    """
    bucket = horizon_to_bucket(horizon_days)

    choice = db.scalar(
        select(ForecastEngineChoice).where(
            ForecastEngineChoice.business_id == business_id,
            ForecastEngineChoice.horizon_bucket == bucket,
        )
    )
    if choice is not None:
        return choice.chosen_engine, choice.source

    business = db.get(Business, business_id)
    if business is not None and business.vertical:
        per_vertical = VERTICAL_DEFAULTS.get(business.vertical)
        if per_vertical is not None:
            return per_vertical[bucket], "cold_start_vertical"

    return get_settings().forecast_engine, "cold_start_global"
