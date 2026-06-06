"""
Worker entrypoint for per-business model training.

Kept in its own module (not lumped into forecast_tasks.py) because training is
a separate lifecycle — fired by the user clicking "Retrain" or by the drift
detector — and tends to log/error differently than forecast inference.
"""

from __future__ import annotations

import logging
import uuid

from app.database import get_session_factory

logger = logging.getLogger(__name__)


def train_business_model(business_id: str, model_kind: str = "lightgbm") -> None:
    """Train + register a new model version for one business."""
    bid = uuid.UUID(business_id)
    factory = get_session_factory()
    with factory() as db:
        try:
            if model_kind == "lightgbm":
                from app.modules.forecasting.model_training import (
                    train_lightgbm_for_business,
                )

                row = train_lightgbm_for_business(bid, db)
                logger.info(
                    "Trained lightgbm for biz=%s id=%s baseline_wape=%s",
                    business_id, row.id, row.baseline_wape,
                )
            else:
                # Reserved: chronos_lora training will branch here when the
                # GPU pipeline lands.
                raise ValueError(f"Unsupported model_kind: {model_kind!r}")
        except Exception as exc:  # noqa: BLE001
            logger.exception("Model training failed for biz %s: %s", business_id, exc)
            raise
