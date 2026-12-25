import math

import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
                             log_loss, mean_absolute_error,
                             mean_squared_error, r2_score)


def classification_metrics(y_true, y_pred, probabilities=None, labels=(1, 2, 3, 4)):
    result = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
    }
    if probabilities is not None:
        result["log_loss"] = float(log_loss(y_true, probabilities, labels=list(labels)))
        confidence = np.max(probabilities, axis=1)
        correct = np.asarray(y_true) == np.asarray(y_pred)
        bins = np.linspace(0, 1, 11)
        ece = 0.0
        for lower, upper in zip(bins[:-1], bins[1:]):
            mask = (confidence > lower) & (confidence <= upper)
            if mask.any():
                ece += mask.mean() * abs(correct[mask].mean() - confidence[mask].mean())
        result["expected_calibration_error_10bin"] = float(ece)
    return result


def regression_metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = mean_absolute_error(y_true, y_pred)
    rmse = mean_squared_error(y_true, y_pred) ** 0.5
    nonzero = np.abs(y_true) > 1e-9
    mape = np.mean(np.abs((y_true[nonzero] - y_pred[nonzero]) / y_true[nonzero])) if nonzero.any() else np.nan
    return {
        "mae": float(mae),
        "rmse": float(rmse),
        "r2": float(r2_score(y_true, y_pred)),
        "mape": float(mape),
        "bias": float(np.mean(y_pred - y_true)),
    }


def grouped_bootstrap_regression(frame, group_column, actual_column, predicted_column,
                                 iterations=1000, seed=42):
    rng = np.random.default_rng(seed)
    groups = np.asarray(frame[group_column].dropna().unique())
    samples = []
    for _ in range(iterations):
        selected = rng.choice(groups, size=len(groups), replace=True)
        pieces = [frame[frame[group_column] == group] for group in selected]
        sample = pd.concat(pieces, ignore_index=True)
        samples.append(regression_metrics(sample[actual_column], sample[predicted_column]))
    result = {}
    for metric in ("mae", "rmse", "r2", "mape", "bias"):
        values = np.asarray([sample[metric] for sample in samples], dtype=float)
        result[metric] = {
            "lower_95": float(np.nanquantile(values, 0.025)),
            "upper_95": float(np.nanquantile(values, 0.975)),
        }
    return result


def conformal_quantile(absolute_residuals, alpha=0.10):
    residuals = np.sort(np.asarray(absolute_residuals, dtype=float))
    n = len(residuals)
    if n == 0:
        return np.nan
    rank = min(n, math.ceil((n + 1) * (1 - alpha)))
    return float(residuals[rank - 1])


def interval_metrics(actual, lower, upper):
    actual = np.asarray(actual, dtype=float)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)
    return {
        "coverage": float(np.mean((actual >= lower) & (actual <= upper))),
        "mean_width_t_ha": float(np.mean(upper - lower)),
    }
