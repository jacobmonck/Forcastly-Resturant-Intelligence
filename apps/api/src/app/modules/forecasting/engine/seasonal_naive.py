"""
Seasonal-naive baseline engine.

For each future date d we predict the mean of the last 4 observations on the
same day-of-week. Sounds dumb, but on sparse / very-low-volume series with a
clean weekly cycle (small bakery, single-item food truck) it's a strong
baseline and frequently beats more complex models that overfit thin data.

It's the third candidate in the rolling backtest — if Chronos and LightGBM
both lose to this, it usually means the dataset is too thin or too noisy for
the heavier models and we shouldn't pretend otherwise.
"""

from __future__ import annotations

import pandas as pd

from app.exceptions import ForecastError
from app.modules.forecasting.engine.base import ForecastEngine

LOOKBACK_WEEKS = 4
LOW_MULTIPLIER = 0.75
HIGH_MULTIPLIER = 1.25


class SeasonalNaiveEngine(ForecastEngine):
    @property
    def model_id(self) -> str:
        return "seasonal-naive-v1"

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

        ctx = context_df.copy()
        ctx["date"] = pd.to_datetime(ctx["date"])

        fut = future_df.copy()
        fut["date"] = pd.to_datetime(fut["date"])

        out: list[dict] = []
        for sid, fut_group in fut.groupby("series_id", sort=False):
            ctx_group = ctx[ctx["series_id"] == sid]
            if ctx_group.empty:
                continue
            ctx_group = ctx_group.sort_values("date")
            overall_mean = float(ctx_group["units_sold"].mean())

            for _, row in fut_group.sort_values("date").head(prediction_length).iterrows():
                d = row["date"]
                same_dow = ctx_group[ctx_group["date"].dt.dayofweek == d.dayofweek].tail(
                    LOOKBACK_WEEKS
                )
                value = (
                    float(same_dow["units_sold"].mean())
                    if not same_dow.empty
                    else overall_mean
                )
                out.append(
                    {
                        "series_id": sid,
                        "date": d,
                        "0.1": max(0.0, value * LOW_MULTIPLIER),
                        "0.5": value,
                        "0.9": value * HIGH_MULTIPLIER,
                    }
                )

        if not out:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])
        return pd.DataFrame(out)
