"""Recommendation ranking, multi-criteria scoring, dual-sourcing, and KPIs."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from nassau.data.load import load_factories, load_processed_orders
from nassau.engine.scenario import (
    _merge_assumptions,
    list_dual_sourcing_pairs,
    simulate,
    simulate_dual_sourcing,
)
from nassau.engine.transit import filter_orders
from nassau.models.predict import load_model_artifact


def _minmax_normalize(series: pd.Series) -> pd.Series:
    """Normalize a numeric series to [0, 1] handling constant values cleanly."""
    if series.empty:
        return series
    lo = float(series.min())
    hi = float(series.max())
    if hi > lo:
        return (series - lo) / (hi - lo)
    return pd.Series(np.where(series > 0.0, 1.0, 0.0), index=series.index)


def evaluate_all_scenarios(
    filters: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Evaluate all products (or the filtered product) across all five factories."""
    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()

    filtered = filter_orders(all_orders, filters)
    if filtered.empty:
        return pd.DataFrame()

    product_ids = sorted(filtered["product_id"].unique().tolist())
    frames = [
        simulate(
            product_id=pid,
            filters=filters,
            assumptions=cfg,
            orders=all_orders,
            factories=fac_df,
            model_artifact=art,
        )
        for pid in product_ids
    ]
    non_empty = [f for f in frames if not f.empty]
    if not non_empty:
        return pd.DataFrame()
    return pd.concat(non_empty, ignore_index=True)


def recommend(
    filters: dict[str, Any] | None = None,
    weight: float = 0.5,
    top_n: int = 10,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Rank feasible non-current factory moves by weighted speed vs profit score."""
    if not 0.0 <= float(weight) <= 1.0:
        raise ValueError("weight must be between 0.0 and 1.0.")

    all_scenarios = evaluate_all_scenarios(
        filters=filters,
        assumptions=assumptions,
        orders=orders,
        factories=factories,
        model_artifact=model_artifact,
    )
    if all_scenarios.empty:
        return pd.DataFrame()

    candidates = all_scenarios.loc[
        all_scenarios["feasible"] & (~all_scenarios["is_current"])
    ].copy()
    if candidates.empty:
        return pd.DataFrame()

    candidates["days_saved"] = (
        candidates["current_est_days"] - candidates["est_days"]
    ).round(4)

    # Filter out strictly dominated moves (neither faster nor more profitable)
    candidates = candidates.loc[
        (candidates["days_saved"] > 0.0) | (candidates["profit_change_usd"] > 0.0)
    ].copy()
    if candidates.empty:
        return pd.DataFrame()

    candidates["speed_norm"] = _minmax_normalize(candidates["days_saved"])
    candidates["profit_norm"] = _minmax_normalize(candidates["profit_change_usd"])
    w = float(weight)
    candidates["score"] = (
        w * candidates["speed_norm"] + (1.0 - w) * candidates["profit_norm"]
    ).round(6)

    positive = candidates.loc[candidates["score"] > 0.0].copy()
    if positive.empty:
        return pd.DataFrame()

    positive = positive.sort_values(
        by=["score", "profit_change_usd", "distance_reduction_pct", "product_id", "factory_id"],
        ascending=[False, False, False, True, True],
    ).reset_index(drop=True)
    positive.insert(0, "rank", np.arange(1, len(positive) + 1))
    positive["move"] = positive["current_factory_id"] + " -> " + positive["factory_id"]

    return positive.head(int(top_n)).reset_index(drop=True)


def recommend_dual_sourcing(
    filters: dict[str, Any] | None = None,
    weight: float = 0.5,
    top_n: int = 10,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Rank feasible two-factory dual-sourcing options assigning each order to the nearer plant."""
    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()

    filtered = filter_orders(all_orders, filters)
    if filtered.empty:
        return pd.DataFrame()

    product_ids = sorted(filtered["product_id"].unique().tolist())
    pairs = list_dual_sourcing_pairs(fac_df["factory_id"].tolist())

    rows: list[dict[str, Any]] = []
    for pid in product_ids:
        for pair in pairs:
            res = simulate_dual_sourcing(
                product_id=pid,
                factory_pair=pair,
                filters=filters,
                assumptions=cfg,
                orders=all_orders,
                factories=fac_df,
                model_artifact=art,
            )
            if not res["feasible"]:
                continue
            days_saved = float(res["current_est_days"] - res["est_days"])
            if days_saved <= 0.0 and res["profit_change_usd"] <= 0.0:
                continue
            s1, s2 = res["splits"]
            rows.append(
                {
                    "product_id": res["product_id"],
                    "product_name": res["product_name"],
                    "division": res["division"],
                    "current_factory_id": res["current_factory_id"],
                    "factory_pair": res["factory_pair"],
                    "order_lines": res["order_lines"],
                    "units": res["units"],
                    "current_distance_mi": res["current_distance_mi"],
                    "distance_mi": res["distance_mi"],
                    "distance_change_pct": res["distance_change_pct"],
                    "distance_reduction_pct": res["distance_reduction_pct"],
                    "current_est_days": res["current_est_days"],
                    "est_days": res["est_days"],
                    "days_saved": round(days_saved, 4),
                    "days_change_pct": res["days_change_pct"],
                    "profit_change_usd": res["profit_change_usd"],
                    "split_summary": (
                        f"{s1['factory_id']} {s1['unit_share_pct']:.1f}% / "
                        f"{s2['factory_id']} {s2['unit_share_pct']:.1f}%"
                    ),
                }
            )

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)
    df["speed_norm"] = _minmax_normalize(df["days_saved"])
    df["profit_norm"] = _minmax_normalize(df["profit_change_usd"])
    w = float(weight)
    df["score"] = (w * df["speed_norm"] + (1.0 - w) * df["profit_norm"]).round(6)
    df = df.loc[df["score"] > 0.0].sort_values(
        by=["score", "profit_change_usd", "distance_reduction_pct"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    df.insert(0, "rank", np.arange(1, len(df) + 1))
    return df.head(int(top_n)).reset_index(drop=True)


def compute_recommendation_kpis(
    orders: pd.DataFrame,
    all_scenarios: pd.DataFrame,
    assumptions: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute portfolio coverage and assumption-status KPIs from PRD section 7."""
    cfg = _merge_assumptions(assumptions)
    cost_indices = list(cfg.get("factory_cost_index", {}).values())
    equal_cost_indices = len(set(round(float(x), 6) for x in cost_indices)) <= 1

    if orders.empty or all_scenarios.empty:
        return {
            "total_products": 0,
            "covered_products": 0,
            "recommendation_coverage_products_pct": 0.0,
            "total_units": 0,
            "covered_units": 0,
            "recommendation_coverage_units_pct": 0.0,
            "equal_cost_indices": equal_cost_indices,
        }

    feasible_alts = all_scenarios.loc[
        all_scenarios["feasible"] & (~all_scenarios["is_current"])
    ]
    covered_pids = set(feasible_alts["product_id"].unique().tolist())

    total_products = int(orders["product_id"].nunique())
    covered_products = len(covered_pids)
    total_units = int(orders["units"].sum())
    covered_units = int(orders.loc[orders["product_id"].isin(covered_pids), "units"].sum())

    return {
        "total_products": total_products,
        "covered_products": covered_products,
        "recommendation_coverage_products_pct": round(
            covered_products / total_products * 100.0, 2
        ) if total_products > 0 else 0.0,
        "total_units": total_units,
        "covered_units": covered_units,
        "recommendation_coverage_units_pct": round(
            covered_units / total_units * 100.0, 2
        ) if total_units > 0 else 0.0,
        "equal_cost_indices": equal_cost_indices,
    }
