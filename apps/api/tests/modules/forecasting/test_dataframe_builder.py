from __future__ import annotations

import uuid
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from app.exceptions import InsufficientDataError, MissingCovariateError
from app.modules.forecasting.dataframe_builder import (
    build_context_dataframe,
    build_future_dataframe,
)


def make_mock_obs(n: int, start: date):
    obs = []
    for i in range(n):
        m = MagicMock()
        m.date = start + timedelta(days=i)
        m.units_sold = 10.0 + i
        obs.append(m)
    return obs


def make_mock_covariates(location_id, start: date, n: int):
    covs = []
    kinds = [
        "temp_high_c",
        "temp_low_c",
        "precipitation_mm",
        "snowfall_mm",
        "is_weekend",
        "is_holiday",
        "promotion_active",
        "discount_pct",
    ]
    for i in range(n):
        d = start + timedelta(days=i)
        for kind in kinds:
            m = MagicMock()
            m.date = d
            m.kind = kind
            m.float_value = 20.0 if "temp" in kind else 0.0
            m.int_value = None
            m.bool_value = None
            covs.append(m)
    return covs


def test_build_context_dataframe_success():
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    item_id = uuid.uuid4()
    start = date(2026, 1, 1)

    sales_repo = MagicMock()
    sales_repo.get_history_for_series.return_value = make_mock_obs(60, start)

    cov_repo = MagicMock()
    cov_repo.get_for_location_range.return_value = make_mock_covariates(loc_id, start, 60)

    df = build_context_dataframe(
        biz_id, loc_id, item_id, date(2026, 3, 1), sales_repo, cov_repo, min_history_days=30
    )
    assert len(df) == 60
    assert "series_id" in df.columns
    assert "units_sold" in df.columns
    assert "temp_high_c" in df.columns


def test_build_context_dataframe_insufficient_data():
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    item_id = uuid.uuid4()

    sales_repo = MagicMock()
    sales_repo.get_history_for_series.return_value = make_mock_obs(10, date(2026, 1, 1))
    cov_repo = MagicMock()

    with pytest.raises(InsufficientDataError):
        build_context_dataframe(
            biz_id, loc_id, item_id, date(2026, 1, 12), sales_repo, cov_repo, min_history_days=30
        )


def test_build_future_dataframe_missing_weather():
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    item_id = uuid.uuid4()

    cov_repo = MagicMock()
    cov_repo.get_for_location_range.return_value = []

    with pytest.raises(MissingCovariateError):
        build_future_dataframe(biz_id, loc_id, item_id, date(2026, 3, 1), 7, cov_repo)


def test_build_future_dataframe_success():
    biz_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    item_id = uuid.uuid4()

    cov_repo = MagicMock()
    cov_repo.get_for_location_range.return_value = make_mock_covariates(loc_id, date(2026, 3, 1), 7)

    df = build_future_dataframe(biz_id, loc_id, item_id, date(2026, 3, 1), 7, cov_repo)
    assert len(df) == 7
    assert "units_sold" not in df.columns
    assert "temp_high_c" in df.columns
