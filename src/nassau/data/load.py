"""Raw order and reference table loaders."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from nassau.config import (
    FACTORIES_PATH,
    PROCESSED_ORDERS_PATH,
    PRODUCTS_PATH,
    PUBLIC_ORDERS_PATH,
    RAW_DATA_PATH,
    STATE_CENTROIDS_PATH,
)


def load_orders(path: Path | str | None = None) -> pd.DataFrame:
    """Load the raw Nassau Candy orders CSV preserving string identifiers."""
    target = Path(path) if path is not None else RAW_DATA_PATH
    return pd.read_csv(
        target,
        dtype={
            "Postal Code": str,
            "Customer ID": str,
            "Order ID": str,
            "Product ID": str,
        },
    )


def load_factories(path: Path | str | None = None) -> pd.DataFrame:
    """Load the factories reference table."""
    target = Path(path) if path is not None else FACTORIES_PATH
    return pd.read_csv(target, dtype={"factory_id": str, "name": str})


def load_products(path: Path | str | None = None) -> pd.DataFrame:
    """Load the products reference table."""
    target = Path(path) if path is not None else PRODUCTS_PATH
    return pd.read_csv(
        target,
        dtype={
            "product_id": str,
            "name": str,
            "division": str,
            "current_factory_id": str,
        },
    )


def load_state_centroids(path: Path | str | None = None) -> pd.DataFrame:
    """Load the state and province centroid reference table."""
    target = Path(path) if path is not None else STATE_CENTROIDS_PATH
    return pd.read_csv(target, dtype={"state_province": str, "country": str})


def load_processed_orders(path: Path | str | None = None) -> pd.DataFrame:
    """Load processed orders, falling back to the aggregated public dataset if absent."""
    if path is not None:
        target = Path(path)
    elif PROCESSED_ORDERS_PATH.exists():
        target = PROCESSED_ORDERS_PATH
    else:
        target = PUBLIC_ORDERS_PATH

    df = pd.read_parquet(target)
    drop_cols = [c for c in ("customer_id", "city", "postal_code") if c in df.columns]
    if drop_cols:
        df = df.drop(columns=drop_cols)
    return df
