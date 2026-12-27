"""Phase 3 tests for order-to-ship delay model training, evaluation, and prediction."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nassau.config import METRICS_PATH, MODEL_PATH
from nassau.models.predict import (
    get_ship_mode_baselines,
    load_model_artifact,
    predict_days,
)
from nassau.models.train import train_and_save


def test_train_and_save_meets_exit_criteria(tmp_path: Path) -> None:
    model_file = tmp_path / "model.joblib"
    metrics_file = tmp_path / "metrics.json"
    metrics = train_and_save(model_path=model_file, metrics_path=metrics_file)

    assert model_file.exists()
    assert metrics_file.exists()

    expected_models = {
        "ship_mode_mean",
        "linear_regression",
        "random_forest",
        "gradient_boosting",
    }
    assert set(metrics["cv_metrics"].keys()) == expected_models
    assert set(metrics["time_holdout_metrics"].keys()) == expected_models

    selected = metrics["selected_model"]
    assert selected in expected_models
    assert metrics["cv_metrics"][selected]["mae"] <= 0.85
    assert metrics["cv_metrics"][selected]["r2"] >= 0.65
    assert "selection_rationale" in metrics and len(metrics["selection_rationale"]) > 20

    # Leakage guard
    forbidden = {"ship_date", "corrected_ship_date", "raw_lead_days", "lead_days", "lead_flag"}
    assert forbidden.isdisjoint(set(metrics["features"]))

    artifact = load_model_artifact(model_file)
    baselines = get_ship_mode_baselines(artifact)
    assert set(baselines.keys()) == {
        "Same Day",
        "First Class",
        "Second Class",
        "Standard Class",
    }
    assert predict_days("Same Day", artifact) < predict_days("First Class", artifact)
    assert predict_days("First Class", artifact) < predict_days("Second Class", artifact)
    assert predict_days("Second Class", artifact) < predict_days("Standard Class", artifact)
    assert predict_days("Unknown Mode", artifact) == pytest.approx(artifact["global_mean"])


def test_missing_model_raises_file_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Delay model not found"):
        load_model_artifact(tmp_path / "does_not_exist.joblib")


def test_persisted_artifacts_exist_and_deterministic() -> None:
    assert MODEL_PATH.exists()
    assert METRICS_PATH.exists()
    persisted = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    assert persisted["selected_model"] == "ship_mode_mean"
