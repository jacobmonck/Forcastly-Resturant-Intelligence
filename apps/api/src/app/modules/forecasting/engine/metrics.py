from __future__ import annotations

import math

import numpy as np


def compute_mae(actual: list[float], predicted: list[float]) -> float:
    if not actual:
        return 0.0
    return float(np.mean(np.abs(np.array(actual) - np.array(predicted))))


def compute_rmse(actual: list[float], predicted: list[float]) -> float:
    if not actual:
        return 0.0
    return float(math.sqrt(np.mean((np.array(actual) - np.array(predicted)) ** 2)))


def compute_mean_error(actual: list[float], predicted: list[float]) -> float:
    if not actual:
        return 0.0
    return float(np.mean(np.array(predicted) - np.array(actual)))


def compute_wape(actual: list[float], predicted: list[float]) -> float | None:
    """Weighted absolute percentage error, returned as a fraction (e.g. 0.34 == 34%)."""
    total_actual = sum(actual)
    if total_actual == 0:
        return None
    pairs = zip(actual, predicted, strict=False)
    return float(sum(abs(a - p) for a, p in pairs) / total_actual)


def compute_bias_direction(mean_error: float) -> str:
    if mean_error > 0.001:
        return "overpredicting"
    elif mean_error < -0.001:
        return "underpredicting"
    return "no_average_bias"


def compute_all_metrics(actual: list[float], predicted: list[float]) -> dict:
    mae = compute_mae(actual, predicted)
    rmse = compute_rmse(actual, predicted)
    mean_error = compute_mean_error(actual, predicted)
    wape = compute_wape(actual, predicted)
    bias = compute_bias_direction(mean_error)
    return {
        "mae": mae,
        "rmse": rmse,
        "mean_error": mean_error,
        "wape": wape,
        "bias_direction": bias,
        "n_observations": len(actual),
    }
