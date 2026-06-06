from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class ForecastEngine(ABC):
    """Abstract base for all forecast engines."""

    @abstractmethod
    def predict(
        self,
        context_df: pd.DataFrame,
        future_df: pd.DataFrame,
        prediction_length: int,
    ) -> pd.DataFrame:
        """
        Run prediction.

        context_df: historical data with columns [series_id, date, units_sold, ...]
        future_df: future covariate data with columns [series_id, date, ...]
                   Must NOT contain units_sold.
        prediction_length: number of future steps to predict

        Returns DataFrame with columns:
            series_id, date, predicted_units_low, predicted_units_expected, predicted_units_high
        """
        ...

    @property
    @abstractmethod
    def model_id(self) -> str:
        """Return the model identifier string."""
        ...
