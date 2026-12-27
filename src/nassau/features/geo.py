"""Great-circle distance calculations and spatial joins."""

from __future__ import annotations

import numpy as np
import pandas as pd

from nassau.data.load import load_products

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(
    lat1: float | np.ndarray | pd.Series,
    lon1: float | np.ndarray | pd.Series,
    lat2: float | np.ndarray | pd.Series,
    lon2: float | np.ndarray | pd.Series,
) -> float | np.ndarray:
    """Calculate great-circle distance in statute miles between lat/lon coordinates."""
    lat1_rad = np.radians(lat1)
    lon1_rad = np.radians(lon1)
    lat2_rad = np.radians(lat2)
    lon2_rad = np.radians(lon2)

    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    dist = EARTH_RADIUS_MILES * c
    if np.isscalar(lat1) and np.isscalar(lon1) and np.isscalar(lat2) and np.isscalar(lon2):
        return float(dist)
    return np.asarray(dist, dtype=float)


def add_distances(
    df: pd.DataFrame,
    factories: pd.DataFrame,
    centroids: pd.DataFrame,
    products: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Attach current factory assignment (by Product ID) and haversine distance_mi."""
    out = df.copy()

    if "current_factory_id" not in out.columns:
        products_ref = products if products is not None else load_products()
        out = out.merge(
            products_ref[["product_id", "current_factory_id"]],
            on="product_id",
            how="left",
            validate="many_to_one",
        )

    factory_cols = factories.rename(
        columns={
            "factory_id": "current_factory_id",
            "name": "current_factory_name",
            "lat": "factory_lat",
            "lon": "factory_lon",
        }
    )[["current_factory_id", "current_factory_name", "factory_lat", "factory_lon"]]
    out = out.merge(
        factory_cols,
        on="current_factory_id",
        how="left",
        validate="many_to_one",
    )

    centroid_cols = centroids.rename(
        columns={"lat": "dest_lat", "lon": "dest_lon"}
    )[["state_province", "country", "dest_lat", "dest_lon"]]
    out = out.merge(
        centroid_cols,
        on=["state_province", "country"],
        how="left",
        validate="many_to_one",
    )

    if out[["factory_lat", "factory_lon", "dest_lat", "dest_lon"]].isna().any().any():
        raise ValueError("Missing factory or destination coordinates after reference join.")

    out["distance_mi"] = haversine_miles(
        out["factory_lat"].to_numpy(),
        out["factory_lon"].to_numpy(),
        out["dest_lat"].to_numpy(),
        out["dest_lon"].to_numpy(),
    )
    return out
