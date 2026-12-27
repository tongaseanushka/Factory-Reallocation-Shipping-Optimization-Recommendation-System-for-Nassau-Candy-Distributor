"""Cached data, reference, model, and cluster loaders for Streamlit."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

_SRC_DIR = Path(__file__).resolve().parents[2] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from nassau.clustering.routes import cluster_routes
from nassau.config import (
    CLUSTERS_PATH,
    METRICS_PATH,
    MODEL_PATH,
    load_assumptions,
)
from nassau.data.load import (
    load_factories,
    load_processed_orders,
    load_products,
    load_state_centroids,
)
from nassau.models.predict import load_model_artifact


@st.cache_data(show_spinner=False)
def get_orders() -> pd.DataFrame:
    return load_processed_orders()


@st.cache_data(show_spinner=False)
def get_factories() -> pd.DataFrame:
    return load_factories()


@st.cache_data(show_spinner=False)
def get_products() -> pd.DataFrame:
    return load_products()


@st.cache_data(show_spinner=False)
def get_centroids() -> pd.DataFrame:
    return load_state_centroids()


@st.cache_data(show_spinner=False)
def get_default_assumptions() -> dict[str, Any]:
    return load_assumptions()


@st.cache_resource(show_spinner=False)
def get_model_artifact() -> dict[str, Any] | None:
    if not MODEL_PATH.exists():
        return None
    return load_model_artifact(MODEL_PATH)


@st.cache_data(show_spinner=False)
def get_metrics() -> dict[str, Any] | None:
    if not METRICS_PATH.exists():
        return None
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def get_clusters() -> pd.DataFrame:
    if CLUSTERS_PATH.exists():
        return pd.read_parquet(CLUSTERS_PATH)
    art = get_model_artifact()
    if art is None:
        return pd.DataFrame()
    routes, _ = cluster_routes(orders=get_orders(), model_artifact=art, save_path=None)
    return routes


def ensure_model_or_stop() -> dict[str, Any]:
    """Stop rendering with the exact design.md message if the trained model is missing."""
    art = get_model_artifact()
    if art is None:
        st.error("Delay model not found. Run the training command, then reload.")
        st.code("python -m nassau.models.train", language="bash")
        st.stop()
    return art
