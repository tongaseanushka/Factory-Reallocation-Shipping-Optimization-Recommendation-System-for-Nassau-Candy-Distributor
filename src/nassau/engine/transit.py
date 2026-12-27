"""Core transit-time and freight/production profit-change formulas (A2)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def filter_orders(
    orders: pd.DataFrame,
    filters: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Filter processed orders by optional product_id, regions, and ship_modes."""
    if not filters:
        return orders.copy()

    mask = pd.Series(True, index=orders.index)
    product_id = filters.get("product_id")
    if product_id and product_id != "ALL":
        mask &= orders["product_id"] == product_id

    regions = filters.get("regions")
    if regions is not None:
        mask &= orders["region"].isin(regions)

    ship_modes = filters.get("ship_modes")
    if ship_modes is not None:
        mask &= orders["ship_mode"].isin(ship_modes)

    return orders.loc[mask].copy()


def estimate_line_days(
    baseline_days: np.ndarray | pd.Series,
    dist_current_mi: np.ndarray | pd.Series,
    dist_candidate_mi: np.ndarray | pd.Series,
    miles_per_day: float,
) -> np.ndarray:
    """Estimate line-level order-to-ship days under transit-speed assumption A2.

    est_days(f) = max(0, baseline_days(m) + (dist(f, d) - dist(c, d)) / miles_per_day)
    """
    if miles_per_day <= 0:
        raise ValueError("miles_per_day must be positive.")
    base = np.asarray(baseline_days, dtype=float)
    d_cur = np.asarray(dist_current_mi, dtype=float)
    d_cand = np.asarray(dist_candidate_mi, dtype=float)
    return np.maximum(0.0, base + (d_cand - d_cur) / float(miles_per_day))


def estimate_line_profit_change(
    units: np.ndarray | pd.Series,
    unit_cost: np.ndarray | pd.Series,
    dist_current_mi: np.ndarray | pd.Series,
    dist_candidate_mi: np.ndarray | pd.Series,
    cost_index_current: float,
    cost_index_candidate: float,
    freight_rate_usd_per_unit_mile: float,
) -> np.ndarray:
    """Estimate line-level profit change (USD) excluding one-time switching cost.

    delta_profit = units * freight_rate * (dist_c - dist_f)
                 + units * unit_cost * (cost_index_c - cost_index_f)
    """
    u = np.asarray(units, dtype=float)
    uc = np.asarray(unit_cost, dtype=float)
    d_cur = np.asarray(dist_current_mi, dtype=float)
    d_cand = np.asarray(dist_candidate_mi, dtype=float)

    freight_delta = u * float(freight_rate_usd_per_unit_mile) * (d_cur - d_cand)
    production_delta = u * uc * (float(cost_index_current) - float(cost_index_candidate))
    return freight_delta + production_delta
