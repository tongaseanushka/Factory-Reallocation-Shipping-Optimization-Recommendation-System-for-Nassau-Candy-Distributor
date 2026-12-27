"""Phase 6 tests for route clustering, silhouette selection, and seed stability."""

from __future__ import annotations

import pandas as pd

from nassau.clustering.routes import (
    cluster_routes,
    get_high_volume_long_haul_region_products,
    get_high_volume_long_haul_routes,
    get_slow_routes,
)
from nassau.config import CLUSTERS_PATH, PROCESSED_ORDERS_PATH


def test_cluster_routes_stable_and_descriptive() -> None:
    routes, meta = cluster_routes()
    assert CLUSTERS_PATH.exists()
    assert not routes.empty
    assert 2 <= meta["best_k"] <= 6
    assert meta["best_silhouette"] > 0.2
    assert meta["min_seed_ari"] >= 0.90

    assert routes["cluster_name"].notna().all()
    assert routes["cluster_description"].notna().all()
    assert routes["cluster_name"].nunique() == meta["best_k"]

    slow = get_slow_routes(routes, min_lines=10, top_n=10)
    assert not slow.empty
    assert (slow["order_lines"] >= 10).all()

    long_haul = get_high_volume_long_haul_routes(routes, top_n=10)
    assert not long_haul.empty
    assert long_haul["unit_miles"].is_monotonic_decreasing

    orders = pd.read_parquet(PROCESSED_ORDERS_PATH)
    reg_prod = get_high_volume_long_haul_region_products(orders, top_n=10)
    assert not reg_prod.empty
    assert reg_prod["unit_miles"].is_monotonic_decreasing
