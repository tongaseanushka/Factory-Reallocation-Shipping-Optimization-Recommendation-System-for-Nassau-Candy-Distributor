"""Project configuration paths and assumption loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_PATH = DATA_DIR / "raw" / "Nassau_Candy_Distributor.csv"
REFERENCE_DIR = DATA_DIR / "reference"
FACTORIES_PATH = REFERENCE_DIR / "factories.csv"
PRODUCTS_PATH = REFERENCE_DIR / "products.csv"
STATE_CENTROIDS_PATH = REFERENCE_DIR / "state_centroids.csv"
PROCESSED_ORDERS_PATH = DATA_DIR / "processed" / "orders.parquet"
PUBLIC_ORDERS_PATH = DATA_DIR / "processed" / "orders_agg.parquet"

CONFIG_DIR = PROJECT_ROOT / "config"
ASSUMPTIONS_PATH = CONFIG_DIR / "assumptions.yaml"

ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "metrics.json"
CLUSTERS_PATH = ARTIFACTS_DIR / "clusters.parquet"

REPORTS_DIR = PROJECT_ROOT / "reports"
RANDOM_STATE = 42


def load_assumptions(path: Path | str | None = None) -> dict[str, Any]:
    """Load scenario engine assumptions from YAML."""
    target = Path(path) if path is not None else ASSUMPTIONS_PATH
    with target.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)
