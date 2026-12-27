"""Train delay models, evaluate candidates, and save model.joblib and metrics.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from nassau.config import METRICS_PATH, MODEL_PATH, PROCESSED_ORDERS_PATH
from nassau.models.evaluate import (
    ALL_FEATURES,
    TARGET_COLUMN,
    evaluate_models,
    make_candidate_models,
)


def train_and_save(
    orders_path: Path | str | None = None,
    model_path: Path | str | None = None,
    metrics_path: Path | str | None = None,
) -> dict[str, Any]:
    """Evaluate all candidates, fit the selected model on full data, and persist artifacts."""
    src_path = Path(orders_path) if orders_path is not None else PROCESSED_ORDERS_PATH
    df = pd.read_parquet(src_path)

    evaluation = evaluate_models(df)
    selected_name = evaluation["selected_model"]

    estimator = make_candidate_models()[selected_name]
    X_full = df.loc[:, list(ALL_FEATURES)]
    y_full = df[TARGET_COLUMN].to_numpy(dtype=float)
    estimator.fit(X_full, y_full)

    ship_mode_means = (
        df.groupby("ship_mode")[TARGET_COLUMN].mean().round(6).to_dict()
    )
    global_mean = float(df[TARGET_COLUMN].mean())

    artifact = {
        "selected_model_name": selected_name,
        "estimator": estimator,
        "ship_mode_means": {str(k): float(v) for k, v in ship_mode_means.items()},
        "global_mean": global_mean,
        "features": list(ALL_FEATURES),
        "target": TARGET_COLUMN,
    }

    target_model = Path(model_path) if model_path is not None else MODEL_PATH
    target_metrics = Path(metrics_path) if metrics_path is not None else METRICS_PATH
    target_model.parent.mkdir(parents=True, exist_ok=True)
    target_metrics.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(artifact, target_model)

    metrics_payload = {
        **evaluation,
        "ship_mode_baselines_full": artifact["ship_mode_means"],
        "global_mean_full": round(global_mean, 6),
    }
    target_metrics.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    return metrics_payload


if __name__ == "__main__":
    summary = train_and_save()
    print(f"Selected model: {summary['selected_model']}")
    print("GroupKFold CV metrics:", json.dumps(summary["cv_metrics"], indent=2))
    print("Time holdout metrics:", json.dumps(summary["time_holdout_metrics"], indent=2))
