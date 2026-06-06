"""
Per-series LightGBM quantile forecasting engine.

Two modes
---------
1. **Train-on-the-fly** (default when no bundle is loaded). Same behavior as the
   original engine: for each series in the input we fit three LGBMRegressors on
   the spot and predict. Slow but always works.

2. **Persisted bundle** (`engine.load_trained_model(bundle)`). For each series
   that has cached models in the bundle we skip training entirely and just
   recompute features + run inference. ~10–50× faster forecasts and the
   per-business "fine-tune" is what's actually delivered: every series's
   gradient-boosted trees were fit on that one tenant's history.

Bundle shape
------------
A bundle is a plain dict (joblib-serializable) so it can round-trip through
S3 and survive code changes if we add fields:

    {
        "schema_version": 1,
        "model_kind": "lightgbm",
        "trained_at": "2026-06-04T22:30:00+00:00",
        "training_start_date": "2026-03-06",
        "training_end_date": "2026-06-03",
        "feature_columns": [...],
        "series_models": {
            "{business_id}__{location_id}__{item_id}": {
                "0.1": <LGBMRegressor>,
                "0.5": <LGBMRegressor>,
                "0.9": <LGBMRegressor>,
            },
            ...
        },
    }

New series that appear after training fall back to on-the-fly training so a
just-added menu item still gets a forecast.
"""

from __future__ import annotations

import hashlib
import io
import logging
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine
from app.modules.forecasting.engine.features import (
    ENGINEERED_FEATURE_COLUMNS,
    build_features,
    feature_columns_for_frame,
)
from app.shared.timestamps import utcnow

logger = logging.getLogger(__name__)

QUANTILES: tuple[float, float, float] = (0.1, 0.5, 0.9)

# Minimum training rows after dropping lag-NaN warm-up. lag_28 needs 28 days
# of warm-up, plus we want at least 30 actual training samples.
MIN_TRAIN_ROWS = 30

# Bumped when the bundle format breaks compatibility. Old bundles below this
# version are treated as missing (engine falls back to on-the-fly training).
BUNDLE_SCHEMA_VERSION = 1


class LightGBMEngine(ForecastEngine):
    """Per-series LightGBM with quantile loss + engineered features."""

    def __init__(self, trained_bundle: dict | None = None) -> None:
        self._bundle = trained_bundle if _bundle_is_compatible(trained_bundle) else None

    @property
    def model_id(self) -> str:
        return "lightgbm-quantile-v1"

    # ── Bundle (un)loading ────────────────────────────────────────────────

    def load_trained_model(self, bundle: dict | None) -> None:
        """Attach a persisted bundle so inference reuses pre-trained models."""
        self._bundle = bundle if _bundle_is_compatible(bundle) else None

    @property
    def has_trained_bundle(self) -> bool:
        return self._bundle is not None

    # ── Training: produce a serializable bundle from context data ──────────

    def train(
        self,
        context_df: pd.DataFrame,
        training_start_date: date | None = None,
        training_end_date: date | None = None,
    ) -> dict:
        """Fit per-series quantile models over all series in `context_df`.

        Returns a bundle (plain dict) ready to be `serialize_bundle()`d and
        uploaded. Series that fail to train (too few rows, LightGBM error)
        are skipped and logged — at inference time they fall back to the
        on-the-fly path.
        """
        if context_df.empty:
            raise ForecastError("train(): context_df is empty.")
        _ensure_lightgbm_installed()

        series_models: dict[str, dict[float, Any]] = {}
        feature_cols_seen: list[str] | None = None

        for sid in context_df["series_id"].unique():
            ctx = context_df[context_df["series_id"] == sid]
            try:
                models, feat_cols = self._train_single_series(ctx)
            except ForecastError as exc:
                logger.info("Skipping series %s during training: %s", sid, exc)
                continue
            except Exception as exc:  # noqa: BLE001
                logger.exception("Series %s LightGBM training failed: %s", sid, exc)
                continue
            series_models[sid] = models
            if feature_cols_seen is None:
                feature_cols_seen = feat_cols

        if not series_models:
            raise ForecastError(
                "train(): no series had enough usable history to fit a LightGBM model."
            )

        return {
            "schema_version": BUNDLE_SCHEMA_VERSION,
            "model_kind": "lightgbm",
            "model_id": self.model_id,
            "trained_at": utcnow().isoformat(),
            "training_start_date": _iso(training_start_date),
            "training_end_date": _iso(training_end_date),
            "feature_columns": feature_cols_seen or [],
            "series_models": series_models,
        }

    # ── Inference entrypoint ──────────────────────────────────────────────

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

        out_rows: list[dict[str, Any]] = []
        for sid in future_df["series_id"].unique():
            ctx = context_df[context_df["series_id"] == sid]
            fut = future_df[future_df["series_id"] == sid]
            if ctx.empty or fut.empty:
                continue
            try:
                cached = self._cached_models_for(sid)
                if cached is not None:
                    series_rows = self._predict_with_models(
                        sid, ctx, fut, prediction_length, cached
                    )
                else:
                    series_rows = self._predict_series(sid, ctx, fut, prediction_length)
            except Exception:
                logger.exception(
                    "LightGBM failed for series %s, falling back to naive seasonal.", sid
                )
                series_rows = _naive_seasonal(sid, ctx, fut, prediction_length)
            out_rows.extend(series_rows)

        if not out_rows:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])
        return pd.DataFrame(out_rows)

    # ── Helpers ───────────────────────────────────────────────────────────

    def _cached_models_for(self, sid: str) -> dict[float, Any] | None:
        if self._bundle is None:
            return None
        return self._bundle.get("series_models", {}).get(sid)

    def _train_single_series(
        self, ctx_df: pd.DataFrame
    ) -> tuple[dict[float, Any], list[str]]:
        """Train three quantile models on context only (no future rows needed)."""
        import lightgbm as lgb

        ctx = ctx_df.copy()
        ctx["date"] = pd.to_datetime(ctx["date"])
        ctx = ctx.sort_values("date").reset_index(drop=True)

        feats = build_features(ctx, target_col="units_sold")
        feature_cols = feature_columns_for_frame(feats)

        train = feats.dropna(subset=ENGINEERED_FEATURE_COLUMNS)
        if len(train) < MIN_TRAIN_ROWS:
            raise ForecastError(
                f"only {len(train)} usable training rows (need {MIN_TRAIN_ROWS})"
            )

        X_train = train[feature_cols].astype(float).fillna(0.0)
        y_train = train["units_sold"].astype(float)

        models: dict[float, Any] = {}
        for q in QUANTILES:
            m = lgb.LGBMRegressor(**_lgbm_params(q))
            m.fit(X_train, y_train)
            models[q] = m

        return models, feature_cols

    def _predict_series(
        self,
        sid: str,
        ctx_df: pd.DataFrame,
        fut_df: pd.DataFrame,
        horizon: int,
    ) -> list[dict[str, Any]]:
        """On-the-fly: train and predict in one call (original behavior)."""
        models, _ = self._train_single_series(ctx_df)
        return self._predict_with_models(sid, ctx_df, fut_df, horizon, models)

    def _predict_with_models(
        self,
        sid: str,
        ctx_df: pd.DataFrame,
        fut_df: pd.DataFrame,
        horizon: int,
        models: dict[float, Any],
    ) -> list[dict[str, Any]]:
        """Walk-forward inference using pre-fit models."""
        combined = _combine(ctx_df, fut_df)
        n_history = int(combined["units_sold"].notna().sum())

        # The bundled feature_columns are authoritative when a bundle is loaded
        # (so we predict on exactly the columns the model was trained on).
        if self._bundle and self._bundle.get("feature_columns"):
            feature_cols = list(self._bundle["feature_columns"])
            for col in feature_cols:
                if col not in combined.columns:
                    combined[col] = np.nan
        else:
            feats_probe = build_features(combined, target_col="units_sold")
            feature_cols = feature_columns_for_frame(feats_probe)

        history = combined.copy()
        predictions: list[dict[str, Any]] = []
        for h in range(min(horizon, len(fut_df))):
            feats_now = build_features(history, target_col="units_sold")
            idx = n_history + h
            row = feats_now.iloc[idx]
            X = row[feature_cols].astype(float).fillna(0.0).values.reshape(1, -1)
            preds = {q: max(0.0, float(models[q].predict(X)[0])) for q in QUANTILES}
            # Enforce monotonic ordering (LightGBM quantiles can cross).
            lo = min(preds[0.1], preds[0.5], preds[0.9])
            hi = max(preds[0.1], preds[0.5], preds[0.9])
            med = preds[0.5]
            if not (lo <= med <= hi):
                med = float(np.median([preds[0.1], preds[0.5], preds[0.9]]))

            predictions.append(
                {
                    "series_id": sid,
                    "date": row["date"],
                    "0.1": lo,
                    "0.5": med,
                    "0.9": hi,
                }
            )
            history.loc[idx, "units_sold"] = med

        return predictions


# ── Bundle (de)serialization helpers ──────────────────────────────────────


def serialize_bundle(bundle: dict) -> bytes:
    """Pickle the bundle, then prepend an HMAC-SHA256 of the pickle bytes.

    The HMAC key is derived from ``settings.secret_key`` (see
    ``_bundle_hmac_key``); since only the API/worker processes know that
    key, an attacker with write access to the bucket can't produce a
    bundle that ``deserialize_bundle`` will accept. This closes the
    pickle-deserialization-from-untrusted-source RCE vector at the cost
    of an extra 32 bytes per bundle.
    """
    import hmac
    import joblib

    buf = io.BytesIO()
    joblib.dump(bundle, buf, compress=3)
    payload = buf.getvalue()
    mac = hmac.new(_bundle_hmac_key(), payload, hashlib.sha256).digest()
    return mac + payload


def deserialize_bundle(data: bytes) -> dict:
    """Verify the HMAC prefix, then unpickle. Raises ``ValueError`` on any mismatch.

    Bundles without a valid HMAC are *never* fed to ``joblib.load`` —
    pickle is a code-execution format and trusting untrusted bytes is the
    classic recipe for RCE. Old bundles (pre-HMAC) will fail here; the
    engine factory treats that as "no persisted model" and falls back to
    on-the-fly training, which is the safe degradation.
    """
    import hmac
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

    buf = io.BytesIO(payload)
    return joblib.load(buf)


_HMAC_DIGEST_LEN = 32  # SHA-256


def _bundle_hmac_key() -> bytes:
    # Derive a domain-separated key from the application secret. The
    # ``model-bundle:`` prefix prevents cross-protocol reuse if the same
    # secret is ever used to sign other payloads.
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
    return "series_models" in bundle and isinstance(bundle["series_models"], dict)


# ── Internal utilities ────────────────────────────────────────────────────


def _lgbm_params(quantile: float) -> dict[str, Any]:
    return dict(
        objective="quantile",
        alpha=quantile,
        n_estimators=400,
        learning_rate=0.05,
        num_leaves=15,
        min_data_in_leaf=5,
        feature_fraction=0.9,
        bagging_fraction=0.9,
        bagging_freq=1,
        verbose=-1,
    )


def _ensure_lightgbm_installed() -> None:
    try:
        import lightgbm as lgb  # noqa: F401
    except ImportError as e:  # pragma: no cover - hard dep at runtime
        raise ForecastError(
            "lightgbm is not installed. Install with: pip install lightgbm"
        ) from e


def _iso(d: date | datetime | None) -> str | None:
    return d.isoformat() if d is not None else None


def _combine(ctx_df: pd.DataFrame, fut_df: pd.DataFrame) -> pd.DataFrame:
    """Vertically stack ctx + fut, aligning covariate columns; fut.units_sold=NaN."""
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
    combined = combined.sort_values("date").reset_index(drop=True)
    return combined


def _naive_seasonal(
    sid: str,
    ctx_df: pd.DataFrame,
    fut_df: pd.DataFrame,
    horizon: int,
) -> list[dict[str, Any]]:
    """
    Fallback: for each future date, predict the mean of the last 4 same-day-of-week
    observations. Used when LightGBM can't train (e.g. <30 usable rows).
    """
    ctx = ctx_df[["date", "units_sold"]].copy()
    ctx["date"] = pd.to_datetime(ctx["date"])
    ctx = ctx.sort_values("date")

    overall_mean = float(ctx["units_sold"].mean()) if not ctx.empty else 0.0

    rows: list[dict[str, Any]] = []
    for _, fut_row in fut_df.sort_values("date").head(horizon).iterrows():
        d = pd.to_datetime(fut_row["date"])
        same_dow = ctx[ctx["date"].dt.dayofweek == d.dayofweek].tail(4)
        med = float(same_dow["units_sold"].mean()) if not same_dow.empty else overall_mean
        rows.append(
            {
                "series_id": sid,
                "date": d,
                "0.1": max(0.0, med * 0.7),
                "0.5": med,
                "0.9": med * 1.3,
            }
        )
    return rows
