"""
Train a LightGBM model for one business, persist the v2 bundle to object
storage, and register a TrainedModel row.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

import pandas as pd
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.exceptions import ForecastError
from app.modules.forecasting.engine.lightgbm_engine import (
    BUNDLE_SCHEMA_VERSION,
    LightGBMEngine,
    serialize_bundle,
)
from app.modules.forecasting.models import SalesObservation, TrainedModel
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

DEFAULT_TRAINING_WINDOW_DAYS = 90


def train_business_model(
    business_id: uuid.UUID,
    db: Session,
    *,
    window_days: int = DEFAULT_TRAINING_WINDOW_DAYS,
) -> TrainedModel:
    ctx = _load_business_history(business_id, db, window_days=window_days)
    if ctx.empty:
        raise ForecastError(f"No history for business {business_id}.")

    engine = LightGBMEngine()
    start_d = ctx["date"].min()
    end_d = ctx["date"].max()
    if hasattr(start_d, "date"):
        start_d = start_d.date()
    if hasattr(end_d, "date"):
        end_d = end_d.date()
    bundle = engine.train(
        ctx,
        training_start_date=start_d,
        training_end_date=end_d,
    )
    blob = serialize_bundle(bundle)

    version = utcnow().strftime("%Y%m%dT%H%M%SZ")
    storage_key = f"lightgbm/{business_id}/{version}.joblib.hmac"
    storage_uri = _persist_bundle_to_storage(storage_key, blob)

    # Deactivate any prior bundles for this business+kind.
    db.execute(
        update(TrainedModel)
        .where(
            TrainedModel.business_id == business_id,
            TrainedModel.model_kind == "lightgbm",
            TrainedModel.is_active.is_(True),
        )
        .values(is_active=False)
    )

    record = TrainedModel(
        id=uuid.uuid4(),
        business_id=business_id,
        model_kind="lightgbm",
        version=version,
        storage_uri=storage_uri,
        training_start_date=start_d,
        training_end_date=end_d,
        baseline_wape=bundle.get("baseline_wape"),
        metrics_json={
            "lgbm_val_wape": bundle.get("lgbm_val_wape"),
            "baseline_wape": bundle.get("baseline_wape"),
        },
        is_active=True,
        bundle_schema_version=BUNDLE_SCHEMA_VERSION,
    )
    db.add(record)
    db.flush()
    return record


def _load_business_history(
    business_id: uuid.UUID, db: Session, *, window_days: int
) -> pd.DataFrame:
    today = date.today()
    start = today - timedelta(days=window_days)
    stmt = (
        select(
            SalesObservation.business_id,
            SalesObservation.location_id,
            SalesObservation.item_id,
            SalesObservation.date,
            SalesObservation.units_sold,
        )
        .where(SalesObservation.business_id == business_id)
        .where(SalesObservation.date >= start)
    )
    rows = db.execute(stmt).all()
    if not rows:
        return pd.DataFrame(columns=["series_id", "date", "units_sold"])
    df = pd.DataFrame(rows, columns=["business_id", "location_id", "item_id", "date", "units_sold"])
    df["series_id"] = (
        df["business_id"].astype(str) + "__"
        + df["location_id"].astype(str) + "__"
        + df["item_id"].astype(str)
    )
    return df[["series_id", "date", "units_sold"]]


def _persist_bundle_to_storage(key: str, blob: bytes) -> str:
    """Upload bundle bytes to object storage. Tests monkeypatch this."""
    from app.shared.object_storage import put_bytes

    return put_bytes(key, blob)
