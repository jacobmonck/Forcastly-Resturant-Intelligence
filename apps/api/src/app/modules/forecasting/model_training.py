"""
Train + persist a per-business model.

Shape mirrors `engine_evaluator.evaluate_business`: one orchestration function
called from the worker, plus the small `_compute_holdout_metrics` helper that
gives the registry a real WAPE to denormalize for drift comparisons.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from app.config import get_settings
from app.exceptions import ForecastError
from app.modules.forecasting import model_registry
from app.modules.forecasting.dataframe_builder import (
    build_context_dataframe,
    build_future_dataframe,
)
from app.modules.forecasting.engine.lightgbm_engine import (
    LightGBMEngine,
    serialize_bundle,
)
from app.modules.forecasting.engine.metrics import compute_all_metrics
from app.modules.forecasting.repository import (
    CovariateRepository,
    SalesObservationRepository,
)
from app.modules.items.repository import ItemRepository
from app.modules.forecasting.models import TrainedModel

logger = logging.getLogger(__name__)

# How many trailing days to hold out for in-sample evaluation when training a
# persisted model. The model is then RE-TRAINED on the full history before
# being persisted — the holdout exists only to score `baseline_wape`.
TRAINING_HOLDOUT_DAYS = 14


def train_lightgbm_for_business(
    business_id: uuid.UUID,
    db: Session,
) -> TrainedModel:
    """
    Train, evaluate, and register a fresh per-business LightGBM bundle.

    Pipeline:
      1. Pull historical context for every forecastable series.
      2. Train on data ending at `holdout_end = today - HOLDOUT_DAYS`, predict
         the holdout window, compute overall WAPE. That score becomes
         `baseline_wape` — the drift detector compares future rolling WAPE
         against it.
      3. Re-train on the full available history (no holdout) and persist that
         bundle, so production forecasts use the most up-to-date model.

    Raises ForecastError if no series has enough history.
    """
    settings = get_settings()
    sales_repo = SalesObservationRepository(db)
    cov_repo = CovariateRepository(db)
    item_repo = ItemRepository(db)

    series = item_repo.list_forecastable_series(business_id=business_id)
    if not series:
        raise ForecastError(
            f"Business {business_id} has no forecastable series — nothing to train."
        )

    today = date.today()
    holdout_start = today - timedelta(days=TRAINING_HOLDOUT_DAYS - 1)
    holdout_end = today
    holdout_cutoff = today - timedelta(days=TRAINING_HOLDOUT_DAYS)

    # ── Stage 1: training-with-holdout → baseline_wape ────────────────────
    train_frames: list[pd.DataFrame] = []
    holdout_frames: list[pd.DataFrame] = []

    for il in series:
        try:
            ctx_train = build_context_dataframe(
                business_id=business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=holdout_cutoff,
                sales_repo=sales_repo,
                cov_repo=cov_repo,
                min_history_days=settings.min_history_days,
            )
            ctx_full = build_context_dataframe(
                business_id=business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=today,
                sales_repo=sales_repo,
                cov_repo=cov_repo,
                min_history_days=settings.min_history_days,
            )
            fut_holdout = build_future_dataframe(
                business_id=business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                start_date=holdout_start,
                horizon_days=TRAINING_HOLDOUT_DAYS,
                cov_repo=cov_repo,
            )
            train_frames.append(ctx_train)
            holdout_frames.append((il, fut_holdout, ctx_full))
        except Exception as exc:  # noqa: BLE001
            logger.info(
                "Training: skipping series %s/%s/%s — %s",
                business_id, il.location_id, il.item_id, exc,
            )

    if not train_frames:
        raise ForecastError("No series had enough usable history to train.")

    train_df = pd.concat(train_frames, ignore_index=True)

    eval_engine = LightGBMEngine()
    eval_bundle = eval_engine.train(
        train_df,
        training_start_date=_min_date(train_df),
        training_end_date=holdout_cutoff,
    )
    eval_engine.load_trained_model(eval_bundle)

    # Score the held-out window using the just-trained models.
    actuals: list[float] = []
    predicted: list[float] = []
    for il, fut_holdout, ctx_full in holdout_frames:
        # ctx_full goes all the way to today, but the loaded models only knew
        # data through `holdout_cutoff`. We pass ctx_full so feature lookups
        # for the holdout dates have the right warm-up window, but the model
        # itself doesn't see post-cutoff targets at predict time (it's running
        # walk-forward on the future_df).
        ctx_for_pred = ctx_full[ctx_full["date"] <= pd.Timestamp(holdout_cutoff)]
        try:
            pred_df = eval_engine.predict(
                ctx_for_pred, fut_holdout, prediction_length=TRAINING_HOLDOUT_DAYS
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Training holdout predict failed for %s/%s: %s",
                il.location_id, il.item_id, exc,
            )
            continue

        actual_by_date = {
            obs.date: obs.units_sold
            for obs in sales_repo.get_history_for_series(
                business_id=business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=holdout_end,
                min_days=1,
            )
            if obs.date >= holdout_start
        }
        for _, row in pred_df.iterrows():
            pd_date = row["date"]
            if hasattr(pd_date, "date"):
                pd_date = pd_date.date()
            actual = actual_by_date.get(pd_date)
            if actual is None:
                continue
            actuals.append(actual)
            predicted.append(float(row["0.5"]))

    metrics = compute_all_metrics(actuals, predicted) if actuals else {}
    baseline_wape = metrics.get("wape") if metrics else None
    logger.info(
        "Training holdout for biz %s: baseline_wape=%s n=%d",
        business_id, baseline_wape, len(actuals),
    )

    # ── Stage 2: re-train on full history and persist ─────────────────────
    full_frames: list[pd.DataFrame] = []
    for il in series:
        try:
            ctx_full = build_context_dataframe(
                business_id=business_id,
                location_id=il.location_id,
                item_id=il.item_id,
                end_date=today,
                sales_repo=sales_repo,
                cov_repo=cov_repo,
                min_history_days=settings.min_history_days,
            )
            full_frames.append(ctx_full)
        except Exception as exc:  # noqa: BLE001
            logger.info(
                "Stage 2: skipping series %s/%s — %s", il.location_id, il.item_id, exc
            )

    if not full_frames:
        # Extremely unlikely (we got past stage 1 already) but stay defensive.
        raise ForecastError("No usable training data for stage-2 retrain.")

    full_df = pd.concat(full_frames, ignore_index=True)
    prod_engine = LightGBMEngine()
    prod_bundle = prod_engine.train(
        full_df,
        training_start_date=_min_date(full_df),
        training_end_date=today,
    )
    bundle_bytes = serialize_bundle(prod_bundle)

    metrics_record = {
        "holdout": {
            "holdout_start": holdout_start.isoformat(),
            "holdout_end": holdout_end.isoformat(),
            **metrics,
        },
        "n_series_trained": len(prod_bundle.get("series_models", {})),
        "bundle_bytes": len(bundle_bytes),
    }

    row = model_registry.register_new_version(
        business_id=business_id,
        model_kind="lightgbm",
        bundle=prod_bundle,
        bundle_bytes=bundle_bytes,
        training_start_date=_min_date(full_df),
        training_end_date=today,
        baseline_wape=baseline_wape,
        metrics_json=metrics_record,
        db=db,
    )
    return row


def _min_date(df: pd.DataFrame) -> date | None:
    if "date" not in df.columns or df.empty:
        return None
    return pd.to_datetime(df["date"]).min().date()
