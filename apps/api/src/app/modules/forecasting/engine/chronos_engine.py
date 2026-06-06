from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from app.config import get_settings
from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine

logger = logging.getLogger(__name__)

_cached_pipeline: Any | None = None


def _get_device(device_str: str) -> Any:
    """Resolve device string to torch device. Returns 'cpu' if CUDA not available."""
    import torch

    if device_str == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")
    return torch.device(device_str)


def load_chronos_pipeline() -> Any:
    """
    Lazy-load Chronos-2 pipeline. Cached per worker process.
    Must not be called during FastAPI app startup.
    """
    global _cached_pipeline
    if _cached_pipeline is not None:
        return _cached_pipeline

    settings = get_settings()

    try:
        from chronos import Chronos2Pipeline  # type: ignore[import]
    except ImportError as e:
        raise ForecastError(
            "chronos-forecasting package is not installed or import failed. "
            f"Install with: pip install chronos-forecasting>=2.0\nOriginal error: {e}"
        ) from e

    device = _get_device(settings.chronos_device)
    model_id = settings.chronos_model_id
    cache_dir = settings.forecast_model_cache_dir or None

    logger.info("Loading Chronos-2 model: %s on device: %s", model_id, device)

    try:
        pipeline = Chronos2Pipeline.from_pretrained(
            model_id,
            device_map=str(device),
            cache_dir=cache_dir,
        )
    except Exception as e:
        raise ForecastError(
            f"Failed to load Chronos-2 model '{model_id}': {e}. "
            "Ensure model weights are accessible and CHRONOS_MODEL_ID is correct."
        ) from e

    _cached_pipeline = pipeline
    logger.info("Chronos-2 model loaded successfully.")
    return _cached_pipeline


class ChronosEngine(ForecastEngine):
    """
    Production Chronos-2 forecast engine.
    Model is lazy-loaded on first prediction call, not at import time.
    """

    def __init__(self) -> None:
        self._pipeline: Any | None = None
        self._settings = get_settings()

    def _ensure_loaded(self) -> Any:
        if self._pipeline is None:
            self._pipeline = load_chronos_pipeline()
        return self._pipeline

    @property
    def model_id(self) -> str:
        return self._settings.chronos_model_id

    def predict(
        self,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        """
        Run Chronos-2 prediction.

        Uses predict_df API if available, otherwise uses tensor-based predict.
        Returns DataFrame with series_id, date, and quantile columns.
        """
        pipeline = self._ensure_loaded()

        if context_df.empty:
            raise ForecastError("context_df is empty — cannot run forecast.")

        required_context_cols = {"series_id", "date", "units_sold"}
        missing = required_context_cols - set(context_df.columns)
        if missing:
            raise ForecastError(f"context_df is missing required columns: {missing}")

        required_future_cols = {"series_id", "date"}
        missing_future = required_future_cols - set(future_df.columns)
        if missing_future:
            raise ForecastError(f"future_df is missing required columns: {missing_future}")

        if "units_sold" in future_df.columns:
            raise ForecastError("future_df must not contain 'units_sold' column.")

        try:
            return self._run_predict_df(pipeline, context_df, future_df, prediction_length)
        except (AttributeError, TypeError):
            return self._run_predict_tensor(pipeline, context_df, future_df, prediction_length)

    def _run_predict_df(
        self,
        pipeline: Any,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        """Attempt predict_df API — preferred for Chronos-2."""
        ctx = context_df.copy()
        ctx["date"] = pd.to_datetime(ctx["date"])
        ctx = ctx.sort_values(["series_id", "date"])

        fut = future_df.copy()
        fut["date"] = pd.to_datetime(fut["date"])
        fut = fut.sort_values(["series_id", "date"])

        # Chronos-2 predict_df expects column names: item_id, timestamp, target.
        ctx = ctx.rename(columns={"series_id": "item_id", "date": "timestamp", "units_sold": "target"})
        fut_renamed = fut.rename(columns={"series_id": "item_id", "date": "timestamp"})

        result = pipeline.predict_df(
            df=ctx,
            future_df=fut_renamed if not fut_renamed.empty else None,
            prediction_length=prediction_length,
            id_column="item_id",
            timestamp_column="timestamp",
            target="target",
            quantile_levels=[0.1, 0.5, 0.9],
        )

        # Normalize the result back to our internal naming.
        return result.rename(columns={"item_id": "series_id", "timestamp": "date"})

    def _run_predict_tensor(
        self,
        pipeline: Any,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        """Fallback tensor-based predict for older Chronos APIs."""
        import torch

        series_ids = context_df["series_id"].unique()
        rows = []

        for sid in series_ids:
            ctx_series = (
                context_df[context_df["series_id"] == sid].sort_values("date")["units_sold"].values
            )
            fut_dates = future_df[future_df["series_id"] == sid].sort_values("date")["date"].values

            if len(fut_dates) == 0:
                continue

            context_tensor = torch.tensor(ctx_series, dtype=torch.float32).unsqueeze(0)

            forecast = pipeline.predict(
                context=context_tensor,
                prediction_length=prediction_length,
                quantile_levels=[0.1, 0.5, 0.9],
                num_samples=20,
            )

            if hasattr(forecast, "quantile"):
                q10 = forecast.quantile(0.1).squeeze().tolist()
                q50 = forecast.quantile(0.5).squeeze().tolist()
                q90 = forecast.quantile(0.9).squeeze().tolist()
            else:
                samples = forecast.squeeze(0).numpy()
                q10_arr = (
                    samples.quantile(0.1, axis=0)
                    if hasattr(samples, "quantile")
                    else samples.mean(axis=0)
                )
                q10 = [float(x) for x in q10_arr]
                q50 = [float(x) for x in samples.mean(axis=0)]
                q90 = [
                    float(x)
                    for x in (
                        samples.quantile(0.9, axis=0)
                        if hasattr(samples, "quantile")
                        else samples.max(axis=0)
                    )
                ]

            if not isinstance(q10, list):
                q10 = [float(q10)] * prediction_length
                q50 = [float(q50)] * prediction_length
                q90 = [float(q90)] * prediction_length

            for i, dt in enumerate(fut_dates[:prediction_length]):
                rows.append(
                    {
                        "series_id": sid,
                        "date": dt,
                        "0.1": q10[i] if i < len(q10) else 0.0,
                        "0.5": q50[i] if i < len(q50) else 0.0,
                        "0.9": q90[i] if i < len(q90) else 0.0,
                    }
                )

        if not rows:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])

        return pd.DataFrame(rows)
