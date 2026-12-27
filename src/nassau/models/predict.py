"""Inference helpers for the trained order-to-ship delay artifact."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib

from nassau.config import MODEL_PATH


def load_model_artifact(path: Path | str | None = None) -> dict[str, Any]:
    """Load the persisted model.joblib artifact."""
    target = Path(path) if path is not None else MODEL_PATH
    if not target.exists():
        raise FileNotFoundError(
            f"Delay model not found at {target}. Run `python -m nassau.models.train` first."
        )
    return joblib.load(target)


def get_ship_mode_baselines(artifact: dict[str, Any] | None = None) -> dict[str, float]:
    """Return learned ship-mode baseline order-to-ship delay in days."""
    art = artifact if artifact is not None else load_model_artifact()
    return dict(art["ship_mode_means"])


def predict_days(ship_mode: str, artifact: dict[str, Any] | None = None) -> float:
    """Predict baseline order-to-ship delay in days for a given ship mode."""
    art = artifact if artifact is not None else load_model_artifact()
    means = art["ship_mode_means"]
    if ship_mode in means:
        return float(means[ship_mode])
    return float(art["global_mean"])
