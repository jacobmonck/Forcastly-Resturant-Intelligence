from __future__ import annotations

import logging
import uuid
from typing import TYPE_CHECKING

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def get_forecast_engine(
    business_id: uuid.UUID | None = None,
    db: "Session | None" = None,
) -> ForecastEngine:
    """Return the LightGBM engine, loading a persisted bundle when available."""
    from app.modules.forecasting.engine.lightgbm_engine import LightGBMEngine

    engine = LightGBMEngine()
    bundle = _load_bundle_if_available(business_id, db)
    if bundle is not None:
        engine.load_trained_model(bundle)
    return engine


def get_forecast_engine_for_test(name: str) -> ForecastEngine:
    """Test-only escape hatch — returns the mock engine."""
    if name == "test_mock":
        from app.modules.forecasting.engine.mock_engine import MockForecastEngine
        return MockForecastEngine()
    raise ForecastError(f"Unknown test engine: {name!r}")


def _load_bundle_if_available(
    business_id: uuid.UUID | None, db: "Session | None"
) -> dict | None:
    if business_id is None or db is None:
        return None
    try:
        from app.modules.forecasting import model_registry
        return model_registry.load_active_bundle(business_id, "lightgbm", db)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not load persisted lightgbm bundle for biz %s: %s",
            business_id, exc,
        )
        return None
