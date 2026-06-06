from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

from app.config import get_settings
from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# Engines the rolling backtest evaluator will race against each other.
# "test_mock" is intentionally not included — it's a unit-test helper only.
CANDIDATE_ENGINES: tuple[str, ...] = ("chronos", "lightgbm", "seasonal_naive")


def get_forecast_engine(
    name: str | None = None,
    *,
    business_id: uuid.UUID | None = None,
    db: "Session | None" = None,
) -> ForecastEngine:
    """
    Return an engine instance for the given logical name.

    When `name` is None we fall back to the global `FORECAST_ENGINE` setting —
    this preserves the old behaviour for tests and code paths that don't yet
    know about per-business selection.

    When `business_id` + `db` are supplied, engines that support per-business
    persisted bundles (currently LightGBM) load their active bundle from the
    model registry. Failures are non-fatal — the engine quietly falls back to
    its train-on-the-fly behavior. This means callers don't need a separate
    code path for "fine-tuned" vs "vanilla" — the engine handles it.
    """
    chosen = name or get_settings().forecast_engine
    if chosen == "test_mock":
        from app.modules.forecasting.engine.mock_engine import MockForecastEngine

        return MockForecastEngine()
    if chosen == "lightgbm":
        from app.modules.forecasting.engine.lightgbm_engine import LightGBMEngine

        engine = LightGBMEngine()
        bundle = _load_bundle_if_available("lightgbm", business_id, db)
        if bundle is not None:
            engine.load_trained_model(bundle)
        return engine
    if chosen == "seasonal_naive":
        from app.modules.forecasting.engine.seasonal_naive import SeasonalNaiveEngine

        return SeasonalNaiveEngine()
    if chosen == "chronos":
        from app.modules.forecasting.engine.chronos_engine import ChronosEngine

        return ChronosEngine()
    raise ForecastError(f"Unknown forecast engine: {chosen!r}")


def _load_bundle_if_available(
    model_kind: str,
    business_id: uuid.UUID | None,
    db: "Session | None",
) -> dict | None:
    """Look up the active bundle for this business + kind. Failures log + return None."""
    if business_id is None or db is None:
        return None
    try:
        from app.modules.forecasting import model_registry

        return model_registry.load_active_bundle(business_id, model_kind, db)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not load persisted %s bundle for biz %s: %s",
            model_kind, business_id, exc,
        )
        return None
