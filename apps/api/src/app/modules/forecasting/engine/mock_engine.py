from __future__ import annotations

import random

import pandas as pd

from app.modules.forecasting.engine.base import ForecastEngine


class MockForecastEngine(ForecastEngine):
    """
    Test-only mock engine. Must NOT be used in production (FORECAST_ENGINE=chronos in prod).
    Returns deterministic random predictions based on series context mean.
    """

    @property
    def model_id(self) -> str:
        return "mock-engine-v1"

    def predict(
        self,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        rows = []
        rng = random.Random(42)

        for sid in future_df["series_id"].unique():
            ctx = context_df[context_df["series_id"] == sid]
            mean_sales = float(ctx["units_sold"].mean()) if not ctx.empty else 10.0
            fut = future_df[future_df["series_id"] == sid].sort_values("date")

            for _, row in fut.head(prediction_length).iterrows():
                base = max(0.0, mean_sales + rng.gauss(0, mean_sales * 0.1))
                rows.append(
                    {
                        "series_id": sid,
                        "date": row["date"],
                        "0.1": max(0.0, base * 0.8),
                        "0.5": base,
                        "0.9": base * 1.2,
                    }
                )

        if not rows:
            return pd.DataFrame(columns=["series_id", "date", "0.1", "0.5", "0.9"])

        return pd.DataFrame(rows)
