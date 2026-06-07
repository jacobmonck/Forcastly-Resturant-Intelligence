"""
Global per-business LightGBM quantile forecasting engine.

One model per quantile (0.1, 0.5, 0.9) trained on all series in the business
concatenated; series_id is passed as a LightGBM categorical feature. This
shares weekly patterns and holiday effects across menu items and lets cold-
start items get a usable forecast without their own 30-row floor.

Bundle is HMAC-signed (see serialize_bundle / deserialize_bundle).
"""

from __future__ import annotations

import hashlib
import hmac
import io
import logging
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine
from app.modules.forecasting.engine.calibration import (
    CalibrationBundle,
    apply_quantile_calibration,
    fit_quantile_calibration,
)
from app.modules.forecasting.engine.features import (
    ENGINEERED_FEATURE_COLUMNS,
    build_features,
    feature_columns_for_frame,
)
from app.modules.forecasting.engine.seasonal_naive import SeasonalNaiveEngine
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

QUANTILES: tuple[float, float, float] = (0.1, 0.5, 0.9)
MIN_TRAIN_ROWS = 30
BUNDLE_SCHEMA_VERSION = 2
VALIDATION_DAYS = 14
SAMPLE_WEIGHT_HALFLIFE_DAYS = 60.0
BASELINE_REJECT_MARGIN = 0.95


class LightGBMEngine(ForecastEngine):
    def __init__(self, trained_bundle: dict | None = None) -> None:
        self._bundle = trained_bundle if _bundle_is_compatible(trained_bundle) else None

    @property
    def model_id(self) -> str:
        return "lightgbm-quantile-v2"

    def load_trained_model(self, bundle: dict | None) -> None:
        self._bundle = bundle if _bundle_is_compatible(bundle) else None

    @property
    def has_trained_bundle(self) -> bool:
        return self._bundle is not None

    def train(
        self,
        context_df: pd.DataFrame,
        training_start_date: date | None = None,
        training_end_date: date | None = None,
    ) -> dict:
        if context_df.empty:
            raise ForecastError("train(): context_df is empty.")
        _ensure_lightgbm_installed()
        import lightgbm as lgb

        prepped = _prep_training_frame(context_df)
        if len(prepped) < MIN_TRAIN_ROWS:
            raise ForecastError(
                f"only {len(prepped)} usable training rows (need {MIN_TRAIN_ROWS})."
            )

        series_index = _build_series_index(prepped["series_id"])
        prepped["series_code"] = prepped["series_id"].map(series_index).astype("int64")

        feature_cols = feature_columns_for_frame(prepped)
        feature_cols = [c for c in feature_cols if c != "series_id"]
        feature_cols = ["series_code", *feature_cols]

        split_date = prepped["date"].max() - pd.Timedelta(days=VALIDATION_DAYS)
        train_df = prepped[prepped["date"] <= split_date]
        val_df = prepped[prepped["date"] > split_date]
        if len(train_df) < MIN_TRAIN_ROWS or val_df.empty:
            raise ForecastError(
                "Not enough history to carve out a validation window."
            )

        X_train = train_df[feature_cols].astype(float).fillna(0.0)
        y_train = train_df["units_sold"].astype(float)
        X_val = val_df[feature_cols].astype(float).fillna(0.0)
        y_val = val_df["units_sold"].astype(float)

        weights = _exponential_recency_weights(train_df["date"])

        quantile_models: dict[float, Any] = {}
        val_predictions: dict[float, list[float]] = {}
        for q in QUANTILES:
            m = lgb.LGBMRegressor(**_lgbm_params(q))
            m.fit(
                X_train, y_train,
                sample_weight=weights,
                eval_set=[(X_val, y_val)],
                categorical_feature=["series_code"],
                callbacks=[lgb.early_stopping(stopping_rounds=50, verbose=False)],
            )
            quantile_models[q] = m
            val_predictions[q] = m.predict(X_val).tolist()

        calibration = fit_quantile_calibration(
            actuals=y_val.tolist(),
            raw=val_predictions,
        )
        calibrated_val = apply_quantile_calibration(calibration, raw=val_predictions)

        baseline_wape = _seasonal_naive_val_wape(prepped, split_date)
        from app.modules.forecasting.engine.metrics import compute_wape
        lgbm_val_wape = compute_wape(
            y_val.tolist(),
            calibrated_val[0.5],
        )
        if lgbm_val_wape is None:
            raise ForecastError("Validation WAPE undefined (zero actuals).")
        if baseline_wape is not None and lgbm_val_wape >= baseline_wape * BASELINE_REJECT_MARGIN:
            raise ForecastError(
                f"LightGBM val WAPE {lgbm_val_wape:.4f} is not measurably "
                f"better than seasonal-naive baseline {baseline_wape:.4f} "
                f"(margin {BASELINE_REJECT_MARGIN}); refusing to ship bundle."
            )

        return {
            "schema_version": BUNDLE_SCHEMA_VERSION,
            "model_kind": "lightgbm",
            "model_id": self.model_id,
            "trained_at": utcnow().isoformat(),
            "training_start_date": _iso(training_start_date),
            "training_end_date": _iso(training_end_date),
            "feature_columns": feature_cols,
            "categorical_features": ["series_code"],
            "series_index": series_index,
            "quantile_models": quantile_models,
            "calibration": calibration,
            "baseline_wape": baseline_wape,
            "lgbm_val_wape": lgbm_val_wape,
        }

    def predict(
        self,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        if context_df.empty:
            raise ForecastError("context_df is empty.")
        required_ctx = {"series_id", "date", "units_sold"}
        missing = required_ctx - set(context_df.columns)
        if missing:
            raise ForecastError(f"context_df missing required columns: {missing}")
        if "series_id" not in future_df.columns or "date" not in future_df.columns:
            raise ForecastError("future_df must contain series_id and date.")
        if "units_sold" in future_df.columns:
            raise ForecastError("future_df must not contain units_sold.")

        _ensure_lightgbm_installed()

        if self._bundle is None:
            bundle = self.train(context_df)
            self._bundle = bundle

        series_index: dict[str, int] = self._bundle["series_index"]
        feature_cols: list[str] = self._bundle["feature_columns"]
        quantile_models: dict[float, Any] = self._bundle["quantile_models"]
        calibration: CalibrationBundle | None = self._bundle.get("calibration")

        out_rows: list[dict[str, Any]] = []
        unknown_series: list[str] = []
        for sid in future_df["series_id"].unique():
            if sid not in series_index:
                unknown_series.append(sid)
                continue
            ctx = context_df[context_df["series_id"] == sid]
            fut = future_df[future_df["series_id"] == sid]
            if ctx.empty or fut.empty:
                continue
            try:
                out_rows.extend(
                    self._predict_known_series(
                        sid=sid,
                        ctx=ctx, fut=fut,
                        horizon=prediction_length,
                        series_code=series_index[sid],
                        feature_cols=feature_cols,
                        quantile_models=quantile_models,
                        calibration=calibration,
                    )
                )
            except Exception:
                logger.exception("LightGBM inference failed for series %s, naive fallback.", sid)
                out_rows.extend(_naive_rows(sid, ctx, fut, prediction_length))

        for sid in unknown_series:
            ctx = context_df[context_df["series_id"] == sid]
            fut = future_df[future_df["series_id"] == sid]
            if ctx.empty or fut.empty:
                continue
            out_rows.extend(_naive_rows(sid, ctx, fut, prediction_length))

        if not out_rows:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])
        return pd.DataFrame(out_rows)

    def _predict_known_series(
        self,
        *,
        sid: str,
        ctx: pd.DataFrame,
        fut: pd.DataFrame,
        horizon: int,
        series_code: int,
        feature_cols: list[str],
        quantile_models: dict[float, Any],
        calibration: CalibrationBundle | None,
    ) -> list[dict[str, Any]]:
        combined = _combine(ctx, fut)
        combined["series_code"] = series_code
        n_history = int(combined["units_sold"].notna().sum())

        history = combined.copy()
        raw_per_q: dict[float, list[float]] = {q: [] for q in QUANTILES}
        dates: list[Any] = []
        for h in range(min(horizon, len(fut))):
            feats = build_features(history, target_col="units_sold")
            feats["series_code"] = series_code
            idx = n_history + h
            row = feats.iloc[idx]
            for col in feature_cols:
                if col not in feats.columns:
                    feats[col] = np.nan
            X = feats.loc[[idx], feature_cols].astype(float).fillna(0.0).values
            preds = {q: max(0.0, float(quantile_models[q].predict(X)[0])) for q in QUANTILES}
            for q in QUANTILES:
                raw_per_q[q].append(preds[q])
            dates.append(row["date"])
            history.loc[idx, "units_sold"] = preds[0.5]

        calibrated = apply_quantile_calibration(calibration, raw=raw_per_q)
        return [
            {
                "series_id": sid,
                "date": dates[i],
                "0.1": max(0.0, calibrated[0.1][i]),
                "0.5": max(0.0, calibrated[0.5][i]),
                "0.9": max(0.0, calibrated[0.9][i]),
            }
            for i in range(len(dates))
        ]


def serialize_bundle(bundle: dict) -> bytes:
    import joblib

    buf = io.BytesIO()
    joblib.dump(bundle, buf, compress=3)
    payload = buf.getvalue()
    mac = hmac.new(_bundle_hmac_key(), payload, hashlib.sha256).digest()
    return mac + payload


def deserialize_bundle(data: bytes) -> dict:
    import joblib

    if len(data) < _HMAC_DIGEST_LEN:
        raise ValueError("Bundle is too small to contain an HMAC prefix.")
    received_mac = data[:_HMAC_DIGEST_LEN]
    payload = data[_HMAC_DIGEST_LEN:]
    expected_mac = hmac.new(_bundle_hmac_key(), payload, hashlib.sha256).digest()
    if not hmac.compare_digest(received_mac, expected_mac):
        raise ValueError(
            "Bundle HMAC verification failed — refusing to deserialize "
            "potentially-untrusted bytes."
        )
    return joblib.load(io.BytesIO(payload))


_HMAC_DIGEST_LEN = 32


def _bundle_hmac_key() -> bytes:
    from app.config import get_settings

    return hashlib.sha256(
        b"model-bundle:" + get_settings().secret_key.encode("utf-8")
    ).digest()


def _bundle_is_compatible(bundle: dict | None) -> bool:
    if bundle is None:
        return False
    sv = bundle.get("schema_version")
    if sv != BUNDLE_SCHEMA_VERSION:
        logger.warning(
            "LightGBM bundle schema_version=%r != current %d — ignoring bundle.",
            sv, BUNDLE_SCHEMA_VERSION,
        )
        return False
    required = {"quantile_models", "series_index", "feature_columns"}
    return required.issubset(bundle.keys())


def _ensure_lightgbm_installed() -> None:
    try:
        import lightgbm as lgb  # noqa: F401
    except ImportError as e:
        raise ForecastError("lightgbm is not installed. pip install lightgbm") from e


def _iso(d: date | datetime | None) -> str | None:
    return d.isoformat() if d is not None else None


def _lgbm_params(quantile: float) -> dict[str, Any]:
    return dict(
        objective="quantile",
        alpha=quantile,
        n_estimators=2000,
        learning_rate=0.03,
        num_leaves=31,
        min_data_in_leaf=20,
        feature_fraction=0.8,
        bagging_fraction=0.8,
        bagging_freq=5,
        verbose=-1,
    )


def _build_series_index(series_ids: pd.Series) -> dict[str, int]:
    return {sid: i for i, sid in enumerate(sorted(series_ids.unique()))}


def _prep_training_frame(df: pd.DataFrame) -> pd.DataFrame:
    out_parts: list[pd.DataFrame] = []
    for sid, group in df.groupby("series_id", sort=False):
        g = group.copy()
        g["date"] = pd.to_datetime(g["date"])
        g = g.sort_values("date").reset_index(drop=True)
        feats = build_features(g, target_col="units_sold")
        feats["series_id"] = sid
        feats = feats.dropna(subset=ENGINEERED_FEATURE_COLUMNS)
        out_parts.append(feats)
    if not out_parts:
        return pd.DataFrame()
    return pd.concat(out_parts, ignore_index=True)


def _exponential_recency_weights(dates: pd.Series) -> np.ndarray:
    most_recent = pd.to_datetime(dates).max()
    age_days = (most_recent - pd.to_datetime(dates)).dt.days.astype(float).values
    return np.power(0.5, age_days / SAMPLE_WEIGHT_HALFLIFE_DAYS)


def _seasonal_naive_val_wape(prepped: pd.DataFrame, split_date: pd.Timestamp) -> float | None:
    from app.modules.forecasting.engine.metrics import compute_wape

    val = prepped[prepped["date"] > split_date]
    ctx = prepped[prepped["date"] <= split_date]
    if val.empty or ctx.empty:
        return None

    naive = SeasonalNaiveEngine()
    ctx_in = ctx[["series_id", "date", "units_sold"]].copy()
    fut_in = val[["series_id", "date"]].copy()
    preds = naive.predict(ctx_in, fut_in, prediction_length=len(val))
    if preds.empty:
        return None

    merged = val.merge(
        preds.rename(columns={"0.5": "naive_pred"})[["series_id", "date", "naive_pred"]],
        on=["series_id", "date"],
        how="inner",
    )
    if merged.empty:
        return None
    return compute_wape(
        merged["units_sold"].tolist(),
        merged["naive_pred"].tolist(),
    )


def _combine(ctx_df: pd.DataFrame, fut_df: pd.DataFrame) -> pd.DataFrame:
    ctx = ctx_df.copy()
    fut = fut_df.copy()
    fut["units_sold"] = np.nan
    all_cols = list(dict.fromkeys([*ctx.columns.tolist(), *fut.columns.tolist()]))
    for col in all_cols:
        if col not in ctx.columns:
            ctx[col] = np.nan
        if col not in fut.columns:
            fut[col] = np.nan
    ctx = ctx[all_cols]
    fut = fut[all_cols]
    combined = pd.concat([ctx, fut], ignore_index=True)
    combined["date"] = pd.to_datetime(combined["date"])
    return combined.sort_values("date").reset_index(drop=True)


def _naive_rows(
    sid: str, ctx_df: pd.DataFrame, fut_df: pd.DataFrame, horizon: int
) -> list[dict[str, Any]]:
    naive = SeasonalNaiveEngine()
    ctx_in = ctx_df[["series_id", "date", "units_sold"]].copy()
    fut_in = fut_df[["series_id", "date"]].copy()
    df = naive.predict(ctx_in, fut_in, prediction_length=horizon)
    if df.empty:
        return []
    return df.to_dict("records")
