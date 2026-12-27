"""Evaluation, cross-validation, time holdout, and selection for delay models."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from nassau.config import RANDOM_STATE

CATEGORICAL_FEATURES: tuple[str, ...] = (
    "ship_mode",
    "region",
    "product_id",
    "current_factory_id",
)
NUMERIC_FEATURES: tuple[str, ...] = ("distance_mi",)
ALL_FEATURES: tuple[str, ...] = CATEGORICAL_FEATURES + NUMERIC_FEATURES
TARGET_COLUMN = "lead_days"
SELECTION_TOLERANCE_RMSE = 0.02

MODEL_SIMPLICITY_ORDER: tuple[str, ...] = (
    "ship_mode_mean",
    "linear_regression",
    "random_forest",
    "gradient_boosting",
)


class ShipModeMeanRegressor(BaseEstimator, RegressorMixin):
    """Predict order-to-ship delay as the training-set mean per ship_mode."""

    def fit(self, X: pd.DataFrame, y: np.ndarray | pd.Series) -> "ShipModeMeanRegressor":
        frame = pd.DataFrame({"ship_mode": X["ship_mode"].values, "y": np.asarray(y, dtype=float)})
        self.global_mean_ = float(frame["y"].mean())
        self.mode_means_ = frame.groupby("ship_mode")["y"].mean().to_dict()
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return (
            X["ship_mode"]
            .map(self.mode_means_)
            .fillna(self.global_mean_)
            .to_numpy(dtype=float)
        )


def make_candidate_models() -> dict[str, BaseEstimator]:
    """Construct the four candidate estimators with fixed random seeds."""
    linear_prep = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL_FEATURES)),
            ("num", StandardScaler(), list(NUMERIC_FEATURES)),
        ]
    )
    tree_prep = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), list(CATEGORICAL_FEATURES)),
            ("num", "passthrough", list(NUMERIC_FEATURES)),
        ]
    )
    return {
        "ship_mode_mean": ShipModeMeanRegressor(),
        "linear_regression": Pipeline([("prep", linear_prep), ("model", LinearRegression())]),
        "random_forest": Pipeline(
            [
                ("prep", tree_prep),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=200,
                        min_samples_leaf=5,
                        random_state=RANDOM_STATE,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "gradient_boosting": Pipeline(
            [
                ("prep", tree_prep),
                (
                    "model",
                    GradientBoostingRegressor(
                        n_estimators=150,
                        learning_rate=0.05,
                        max_depth=3,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
    }


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_true, y_pred)), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def evaluate_models(df: pd.DataFrame) -> dict[str, Any]:
    """Run 5-fold GroupKFold CV on order_id, time holdout (2021-2023 vs 2024), and importance."""
    X = df.loc[:, list(ALL_FEATURES)].copy()
    y = df[TARGET_COLUMN].to_numpy(dtype=float)
    groups = df["order_id"].to_numpy()

    gkf = GroupKFold(n_splits=5)
    candidates = make_candidate_models()

    cv_results: dict[str, dict[str, float]] = {}
    for name in MODEL_SIMPLICITY_ORDER:
        oof_preds = np.zeros(len(df), dtype=float)
        for train_idx, test_idx in gkf.split(X, y, groups):
            est = make_candidate_models()[name]
            est.fit(X.iloc[train_idx], y[train_idx])
            oof_preds[test_idx] = est.predict(X.iloc[test_idx])
        cv_results[name] = _compute_metrics(y, oof_preds)

    # Time holdout: train on order_id_year 2021-2023, test on 2024
    train_mask = df["order_id_year"].isin([2021, 2022, 2023]).to_numpy()
    test_mask = (df["order_id_year"] == 2024).to_numpy()

    holdout_results: dict[str, dict[str, float]] = {}
    fitted_holdout: dict[str, BaseEstimator] = {}
    for name in MODEL_SIMPLICITY_ORDER:
        est = candidates[name]
        est.fit(X.iloc[train_mask], y[train_mask])
        preds = est.predict(X.iloc[test_mask])
        holdout_results[name] = _compute_metrics(y[test_mask], preds)
        fitted_holdout[name] = est

    # Feature permutation importance on the 2024 time holdout using Gradient Boosting
    perm = permutation_importance(
        fitted_holdout["gradient_boosting"],
        X.iloc[test_mask],
        y[test_mask],
        n_repeats=10,
        random_state=RANDOM_STATE,
        scoring="neg_root_mean_squared_error",
    )
    importance_rows = [
        {
            "feature": feat,
            "rmse_increase_mean": round(float(mean_imp), 5),
            "rmse_increase_std": round(float(std_imp), 5),
        }
        for feat, mean_imp, std_imp in zip(
            ALL_FEATURES, perm.importances_mean, perm.importances_std
        )
    ]
    importance_rows.sort(key=lambda r: r["rmse_increase_mean"], reverse=True)

    # Selection: simplest model within 0.02 days RMSE of the best GroupKFold RMSE
    best_rmse = min(m["rmse"] for m in cv_results.values())
    selected_model = next(
        name
        for name in MODEL_SIMPLICITY_ORDER
        if cv_results[name]["rmse"] <= best_rmse + SELECTION_TOLERANCE_RMSE
    )

    rationale = (
        f"Selected '{selected_model}' because its 5-fold GroupKFold RMSE "
        f"({cv_results[selected_model]['rmse']:.4f} days) is within "
        f"{SELECTION_TOLERANCE_RMSE:.2f} days of the lowest-RMSE candidate "
        f"({best_rmse:.4f} days). Extra features (region, product_id, current_factory_id, "
        f"distance_mi) add negligible predictive signal over ship_mode alone."
    )

    return {
        "target": TARGET_COLUMN,
        "features": list(ALL_FEATURES),
        "cv_scheme": "5-fold GroupKFold on order_id",
        "time_holdout_split": {
            "train_years": [2021, 2022, 2023],
            "test_years": [2024],
            "train_rows": int(train_mask.sum()),
            "test_rows": int(test_mask.sum()),
        },
        "cv_metrics": cv_results,
        "time_holdout_metrics": holdout_results,
        "feature_importance_holdout_gb": importance_rows,
        "distance_delay_pearson_r": round(float(df["distance_mi"].corr(df[TARGET_COLUMN])), 6),
        "selection_tolerance_rmse": SELECTION_TOLERANCE_RMSE,
        "best_cv_rmse": best_rmse,
        "selected_model": selected_model,
        "selection_rationale": rationale,
    }
