"""Scenario simulation, regional/mode breakdowns, dual-sourcing, and sensitivity."""

from __future__ import annotations

from copy import deepcopy
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from nassau.config import load_assumptions
from nassau.data.load import load_factories, load_processed_orders
from nassau.engine.transit import (
    estimate_line_days,
    estimate_line_profit_change,
    filter_orders,
)
from nassau.features.geo import haversine_miles
from nassau.models.predict import get_ship_mode_baselines, load_model_artifact


def _merge_assumptions(assumptions: dict[str, Any] | None) -> dict[str, Any]:
    base = load_assumptions()
    if assumptions is None:
        return base
    merged = deepcopy(base)
    for k, v in assumptions.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v
    return merged


def _check_feasibility(
    division: str,
    moving_units: float,
    candidate_factory_id: str,
    current_factory_id: str,
    factory_current_units: dict[str, float],
    assumptions: dict[str, Any],
) -> tuple[bool, str, float, float | None]:
    """Evaluate division compatibility and capacity cap for a single move."""
    cur_cap_base = float(factory_current_units.get(candidate_factory_id, 0.0))
    cap_mult = assumptions.get("capacity_cap_multiple")
    cap_units = None if cap_mult is None else float(cap_mult) * cur_cap_base

    if candidate_factory_id == current_factory_id:
        return True, "Current assignment", cur_cap_base, cap_units

    compat_map = assumptions.get("compatibility", {})
    is_compat = bool(compat_map.get(candidate_factory_id, {}).get(division, False))
    proposed_units = cur_cap_base + float(moving_units)

    if not is_compat:
        return (
            False,
            f"Incompatible division ({division})",
            proposed_units,
            cap_units,
        )

    if cap_units is not None and proposed_units > cap_units:
        return (
            False,
            f"Exceeds capacity cap ({proposed_units:,.0f} > {cap_units:,.0f} units)",
            proposed_units,
            cap_units,
        )

    return True, "Feasible", proposed_units, cap_units


def _count_order_lines(sub: pd.DataFrame) -> int:
    if "order_lines" in sub.columns:
        return int(sub["order_lines"].sum())
    return int(len(sub))


def _evaluate_line_subset(
    sub: pd.DataFrame,
    candidate_lat: float,
    candidate_lon: float,
    cost_index_candidate: float,
    cost_index_current: float,
    baselines: dict[str, float],
    assumptions: dict[str, Any],
    candidate_dist_override: np.ndarray | None = None,
) -> dict[str, float]:
    """Aggregate distance, estimated days, and profit change on a filtered slice."""
    units = sub["units"].to_numpy(dtype=float)
    total_units = float(units.sum())
    if total_units <= 0:
        raise ValueError("Cannot evaluate scenario with zero units.")

    d_cur = sub["distance_mi"].to_numpy(dtype=float)
    if candidate_dist_override is not None:
        d_cand = np.asarray(candidate_dist_override, dtype=float)
    else:
        d_cand = haversine_miles(
            candidate_lat,
            candidate_lon,
            sub["dest_lat"].to_numpy(dtype=float),
            sub["dest_lon"].to_numpy(dtype=float),
        )

    base_days = sub["ship_mode"].map(baselines).to_numpy(dtype=float)
    miles_per_day = float(assumptions["miles_per_day"])
    est_days_cur = base_days  # dist_cur - dist_cur == 0
    est_days_cand = estimate_line_days(base_days, d_cur, d_cand, miles_per_day)

    unit_cost = sub["cost"].to_numpy(dtype=float) / units
    profit_delta = estimate_line_profit_change(
        units=units,
        unit_cost=unit_cost,
        dist_current_mi=d_cur,
        dist_candidate_mi=d_cand,
        cost_index_current=cost_index_current,
        cost_index_candidate=cost_index_candidate,
        freight_rate_usd_per_unit_mile=float(assumptions["freight_rate_usd_per_unit_mile"]),
    )

    cur_dist_w = float(np.sum(d_cur * units) / total_units)
    cand_dist_w = float(np.sum(d_cand * units) / total_units)
    cur_days_w = float(np.sum(est_days_cur * units) / total_units)
    cand_days_w = float(np.sum(est_days_cand * units) / total_units)

    dist_change_pct = (
        ((cand_dist_w - cur_dist_w) / cur_dist_w * 100.0) if cur_dist_w > 0 else 0.0
    )

    only_same_day = bool((sub["ship_mode"] == "Same Day").all())
    if only_same_day or cur_days_w <= 0:
        days_change_pct = float("nan")
    else:
        days_change_pct = (cand_days_w - cur_days_w) / cur_days_w * 100.0

    return {
        "order_lines": _count_order_lines(sub),
        "units": int(total_units),
        "current_distance_mi": round(cur_dist_w, 2),
        "distance_mi": round(cand_dist_w, 2),
        "distance_change_pct": round(float(dist_change_pct), 2),
        "distance_reduction_pct": round(float(-dist_change_pct), 2),
        "current_est_days": round(cur_days_w, 3),
        "est_days": round(cand_days_w, 3),
        "days_change_pct": (
            round(float(days_change_pct), 2) if not np.isnan(days_change_pct) else float("nan")
        ),
        "days_reduction_pct": (
            round(float(-days_change_pct), 2) if not np.isnan(days_change_pct) else float("nan")
        ),
        "profit_change_usd": round(float(np.sum(profit_delta)), 2),
    }


def simulate(
    product_id: str,
    filters: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Simulate moving a product to each of the five factories."""
    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    active_filters = dict(filters or {})
    active_filters["product_id"] = product_id
    sub = filter_orders(all_orders, active_filters)
    if sub.empty:
        return pd.DataFrame(
            columns=[
                "product_id",
                "product_name",
                "division",
                "current_factory_id",
                "factory_id",
                "factory_name",
                "is_current",
                "feasible",
                "reason",
                "order_lines",
                "units",
                "current_distance_mi",
                "distance_mi",
                "distance_change_pct",
                "distance_reduction_pct",
                "current_est_days",
                "est_days",
                "days_change_pct",
                "days_reduction_pct",
                "profit_change_usd",
                "switching_cost_usd",
                "proposed_factory_units",
                "capacity_cap_units",
                "confidence",
                "confidence_label",
                "risk_flags",
            ]
        )

    product_name = str(sub["product_name"].iloc[0])
    division = str(sub["division"].iloc[0])
    current_factory_id = str(sub["current_factory_id"].iloc[0])

    factory_current_units = (
        all_orders.groupby("current_factory_id")["units"].sum().astype(float).to_dict()
    )
    cost_indices = cfg["factory_cost_index"]
    cost_idx_cur = float(cost_indices.get(current_factory_id, 1.0))
    moving_units = float(sub["units"].sum())
    switch_cost_cfg = float(cfg.get("switching_cost_usd", 0.0))

    rows: list[dict[str, Any]] = []
    for fac in fac_df.itertuples(index=False):
        fid = str(fac.factory_id)
        is_current = fid == current_factory_id
        feasible, reason, prop_units, cap_units = _check_feasibility(
            division=division,
            moving_units=moving_units,
            candidate_factory_id=fid,
            current_factory_id=current_factory_id,
            factory_current_units=factory_current_units,
            assumptions=cfg,
        )

        if is_current:
            metrics = _evaluate_line_subset(
                sub=sub,
                candidate_lat=float(fac.lat),
                candidate_lon=float(fac.lon),
                cost_index_candidate=cost_idx_cur,
                cost_index_current=cost_idx_cur,
                baselines=baselines,
                assumptions=cfg,
                candidate_dist_override=sub["distance_mi"].to_numpy(dtype=float),
            )
            metrics["distance_change_pct"] = 0.0
            metrics["distance_reduction_pct"] = 0.0
            if not np.isnan(metrics["days_change_pct"]):
                metrics["days_change_pct"] = 0.0
                metrics["days_reduction_pct"] = 0.0
            metrics["profit_change_usd"] = 0.0
        else:
            metrics = _evaluate_line_subset(
                sub=sub,
                candidate_lat=float(fac.lat),
                candidate_lon=float(fac.lon),
                cost_index_candidate=float(cost_indices.get(fid, 1.0)),
                cost_index_current=cost_idx_cur,
                baselines=baselines,
                assumptions=cfg,
            )

        rows.append(
            {
                "product_id": product_id,
                "product_name": product_name,
                "division": division,
                "current_factory_id": current_factory_id,
                "factory_id": fid,
                "factory_name": str(fac.name),
                "is_current": is_current,
                "feasible": feasible,
                "reason": reason,
                **metrics,
                "switching_cost_usd": 0.0 if is_current else switch_cost_cfg,
                "proposed_factory_units": round(prop_units, 1),
                "capacity_cap_units": None if cap_units is None else round(cap_units, 1),
                "confidence": np.nan,
                "confidence_label": "Unassessed",
                "risk_flags": [],
            }
        )

    result = pd.DataFrame(rows)
    try:
        from nassau.engine.risk import assess_risk

        result = assess_risk(
            result,
            assumptions=cfg,
            orders=all_orders,
            factories=fac_df,
            model_artifact=art,
            filters=active_filters,
        )
    except ImportError:
        pass
    return result


def simulate_breakdown(
    product_id: str,
    candidate_factory_id: str,
    group_by: str,
    filters: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Compute What-If comparison grouped by 'region' or 'ship_mode'."""
    if group_by not in {"region", "ship_mode"}:
        raise ValueError("group_by must be 'region' or 'ship_mode'.")

    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    active_filters = dict(filters or {})
    active_filters["product_id"] = product_id
    sub = filter_orders(all_orders, active_filters)
    if sub.empty:
        return pd.DataFrame()

    fac_row = fac_df.loc[fac_df["factory_id"] == candidate_factory_id]
    if fac_row.empty:
        raise ValueError(f"Unknown factory_id: {candidate_factory_id}")
    cand_lat = float(fac_row["lat"].iloc[0])
    cand_lon = float(fac_row["lon"].iloc[0])

    current_factory_id = str(sub["current_factory_id"].iloc[0])
    cost_indices = cfg["factory_cost_index"]
    cost_idx_cur = float(cost_indices.get(current_factory_id, 1.0))
    cost_idx_cand = float(cost_indices.get(candidate_factory_id, 1.0))

    rows: list[dict[str, Any]] = []
    for key, grp in sub.groupby(group_by, sort=True):
        override = (
            grp["distance_mi"].to_numpy(dtype=float)
            if candidate_factory_id == current_factory_id
            else None
        )
        m = _evaluate_line_subset(
            sub=grp,
            candidate_lat=cand_lat,
            candidate_lon=cand_lon,
            cost_index_candidate=cost_idx_cand,
            cost_index_current=cost_idx_cur,
            baselines=baselines,
            assumptions=cfg,
            candidate_dist_override=override,
        )
        rows.append({group_by: str(key), **m})
    return pd.DataFrame(rows)


def sensitivity_grid(
    product_id: str,
    candidate_factory_id: str,
    filters: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Evaluate a product-factory move across transit speed, freight rate, and cost index."""
    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    active_filters = dict(filters or {})
    active_filters["product_id"] = product_id
    sub = filter_orders(all_orders, active_filters)
    if sub.empty:
        return pd.DataFrame()

    fac_row = fac_df.loc[fac_df["factory_id"] == candidate_factory_id]
    if fac_row.empty:
        raise ValueError(f"Unknown factory_id: {candidate_factory_id}")
    cand_lat = float(fac_row["lat"].iloc[0])
    cand_lon = float(fac_row["lon"].iloc[0])

    current_factory_id = str(sub["current_factory_id"].iloc[0])
    cost_idx_cur = float(cfg["factory_cost_index"].get(current_factory_id, 1.0))

    grid_cfg = cfg.get("sensitivity_grid", {})
    speeds = grid_cfg.get("miles_per_day", [300.0, 500.0, 800.0])
    rates = grid_cfg.get("freight_rate_usd_per_unit_mile", [0.0, 0.0001, 0.0003, 0.0005])
    cost_idxs = grid_cfg.get("candidate_cost_index", [0.8, 0.9, 1.0, 1.1, 1.2])

    units = sub["units"].to_numpy(dtype=float)
    total_units = float(units.sum())
    d_cur = sub["distance_mi"].to_numpy(dtype=float)
    d_cand = (
        d_cur
        if candidate_factory_id == current_factory_id
        else haversine_miles(
            cand_lat,
            cand_lon,
            sub["dest_lat"].to_numpy(dtype=float),
            sub["dest_lon"].to_numpy(dtype=float),
        )
    )
    base_days = sub["ship_mode"].map(baselines).to_numpy(dtype=float)
    cur_days_w = float(np.sum(base_days * units) / total_units)
    unit_cost = sub["cost"].to_numpy(dtype=float) / units

    records: list[dict[str, Any]] = []
    for spd in speeds:
        est_d = estimate_line_days(base_days, d_cur, d_cand, float(spd))
        cand_days_w = float(np.sum(est_d * units) / total_units)
        days_delta = cand_days_w - cur_days_w
        for rate in rates:
            for c_idx in cost_idxs:
                profit_delta = float(
                    np.sum(
                        estimate_line_profit_change(
                            units=units,
                            unit_cost=unit_cost,
                            dist_current_mi=d_cur,
                            dist_candidate_mi=d_cand,
                            cost_index_current=cost_idx_cur,
                            cost_index_candidate=float(c_idx),
                            freight_rate_usd_per_unit_mile=float(rate),
                        )
                    )
                )
                beneficial = bool(profit_delta >= 0.0 and days_delta <= 0.0)
                records.append(
                    {
                        "miles_per_day": float(spd),
                        "freight_rate_usd_per_unit_mile": float(rate),
                        "candidate_cost_index": float(c_idx),
                        "est_days": round(cand_days_w, 3),
                        "days_delta": round(days_delta, 3),
                        "profit_change_usd": round(profit_delta, 2),
                        "beneficial": beneficial,
                    }
                )
    return pd.DataFrame(records)


def simulate_dual_sourcing(
    product_id: str,
    factory_pair: tuple[str, str],
    filters: dict[str, Any] | None = None,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate dual-sourcing one product from two factories, assigning each order to the nearer one."""
    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    active_filters = dict(filters or {})
    active_filters["product_id"] = product_id
    sub = filter_orders(all_orders, active_filters)
    if sub.empty:
        raise ValueError(f"No orders match product_id={product_id} with given filters.")

    f1, f2 = factory_pair
    if f1 == f2:
        raise ValueError("Dual-sourcing requires two distinct factories.")

    fac_indexed = fac_df.set_index("factory_id")
    for fid in (f1, f2):
        if fid not in fac_indexed.index:
            raise ValueError(f"Unknown factory_id: {fid}")

    division = str(sub["division"].iloc[0])
    current_factory_id = str(sub["current_factory_id"].iloc[0])
    compat_map = cfg.get("compatibility", {})
    incompat = [
        fid for fid in (f1, f2) if not bool(compat_map.get(fid, {}).get(division, False))
    ]

    dest_lat = sub["dest_lat"].to_numpy(dtype=float)
    dest_lon = sub["dest_lon"].to_numpy(dtype=float)
    d1 = haversine_miles(
        float(fac_indexed.loc[f1, "lat"]),
        float(fac_indexed.loc[f1, "lon"]),
        dest_lat,
        dest_lon,
    )
    d2 = haversine_miles(
        float(fac_indexed.loc[f2, "lat"]),
        float(fac_indexed.loc[f2, "lon"]),
        dest_lat,
        dest_lon,
    )

    choose_f1 = d1 <= d2
    assigned_factory = np.where(choose_f1, f1, f2)
    d_cand = np.where(choose_f1, d1, d2)

    units = sub["units"].to_numpy(dtype=float)
    total_units = float(units.sum())
    units_f1 = float(units[choose_f1].sum())
    units_f2 = float(units[~choose_f1].sum())

    factory_current_units = (
        all_orders.groupby("current_factory_id")["units"].sum().astype(float).to_dict()
    )
    cap_mult = cfg.get("capacity_cap_multiple")

    cap_violations: list[str] = []
    split_details: list[dict[str, Any]] = []
    for fid, assigned_u in ((f1, units_f1), (f2, units_f2)):
        cur_u = float(factory_current_units.get(fid, 0.0))
        if fid == current_factory_id:
            # Current product units already sit inside cur_u; only retained volume stays
            retained_or_added = cur_u - (total_units - assigned_u)
            proposed_u = retained_or_added
        else:
            proposed_u = cur_u + assigned_u
        cap_u = None if cap_mult is None else float(cap_mult) * cur_u
        if cap_u is not None and proposed_u > cap_u:
            cap_violations.append(f"{fid} ({proposed_u:,.0f} > {cap_u:,.0f})")
        split_details.append(
            {
                "factory_id": fid,
                "factory_name": str(fac_indexed.loc[fid, "name"]),
                "assigned_units": int(assigned_u),
                "unit_share_pct": round(assigned_u / total_units * 100.0, 2),
                "proposed_factory_units": round(proposed_u, 1),
                "capacity_cap_units": None if cap_u is None else round(cap_u, 1),
            }
        )

    feasible = len(incompat) == 0 and len(cap_violations) == 0
    if incompat:
        reason = f"Incompatible division ({division}) at {', '.join(incompat)}"
    elif cap_violations:
        reason = f"Exceeds capacity cap at {', '.join(cap_violations)}"
    else:
        reason = "Feasible"

    cost_indices = cfg["factory_cost_index"]
    cost_idx_cur = float(cost_indices.get(current_factory_id, 1.0))
    cost_idx_assigned = np.where(
        choose_f1,
        float(cost_indices.get(f1, 1.0)),
        float(cost_indices.get(f2, 1.0)),
    )

    d_cur = sub["distance_mi"].to_numpy(dtype=float)
    base_days = sub["ship_mode"].map(baselines).to_numpy(dtype=float)
    est_days_cand = estimate_line_days(base_days, d_cur, d_cand, float(cfg["miles_per_day"]))
    unit_cost = sub["cost"].to_numpy(dtype=float) / units
    profit_delta = units * float(cfg["freight_rate_usd_per_unit_mile"]) * (
        d_cur - d_cand
    ) + units * unit_cost * (cost_idx_cur - cost_idx_assigned)

    cur_dist_w = float(np.sum(d_cur * units) / total_units)
    cand_dist_w = float(np.sum(d_cand * units) / total_units)
    cur_days_w = float(np.sum(base_days * units) / total_units)
    cand_days_w = float(np.sum(est_days_cand * units) / total_units)

    dist_change_pct = (cand_dist_w - cur_dist_w) / cur_dist_w * 100.0
    only_same_day = bool((sub["ship_mode"] == "Same Day").all())
    days_change_pct = (
        float("nan")
        if (only_same_day or cur_days_w <= 0)
        else (cand_days_w - cur_days_w) / cur_days_w * 100.0
    )

    return {
        "product_id": product_id,
        "product_name": str(sub["product_name"].iloc[0]),
        "division": division,
        "current_factory_id": current_factory_id,
        "factory_pair": f"{f1} + {f2}",
        "factory_ids": (f1, f2),
        "feasible": feasible,
        "reason": reason,
        "order_lines": _count_order_lines(sub),
        "units": int(total_units),
        "current_distance_mi": round(cur_dist_w, 2),
        "distance_mi": round(cand_dist_w, 2),
        "distance_change_pct": round(float(dist_change_pct), 2),
        "distance_reduction_pct": round(float(-dist_change_pct), 2),
        "current_est_days": round(cur_days_w, 3),
        "est_days": round(cand_days_w, 3),
        "days_change_pct": (
            round(float(days_change_pct), 2) if not np.isnan(days_change_pct) else float("nan")
        ),
        "days_reduction_pct": (
            round(float(-days_change_pct), 2) if not np.isnan(days_change_pct) else float("nan")
        ),
        "profit_change_usd": round(float(np.sum(profit_delta)), 2),
        "splits": split_details,
        "assigned_factory_per_row": assigned_factory,
    }


def list_dual_sourcing_pairs(factory_ids: list[str] | tuple[str, ...]) -> list[tuple[str, str]]:
    """Return all unique unordered factory pairs."""
    return list(combinations(factory_ids, 2))
