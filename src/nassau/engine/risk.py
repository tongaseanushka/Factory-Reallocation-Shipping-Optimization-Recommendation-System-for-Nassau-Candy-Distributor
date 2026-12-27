"""Risk assessment, sensitivity stability, and confidence scoring."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from nassau.data.load import load_factories, load_processed_orders
from nassau.engine.scenario import _merge_assumptions, sensitivity_grid
from nassau.engine.transit import (
    estimate_line_days,
    estimate_line_profit_change,
    filter_orders,
)
from nassau.features.geo import haversine_miles
from nassau.models.predict import get_ship_mode_baselines, load_model_artifact


def _speed_rate_flip_by_product(
    product_id: str,
    candidate_factory_ids: list[str],
    sub: pd.DataFrame,
    fac_indexed: pd.DataFrame,
    baselines: dict[str, float],
    cfg: dict[str, Any],
) -> dict[str, bool]:
    """Check whether profit sign or #1 factory rank flips across speeds and positive freight rates."""
    if sub.empty or not candidate_factory_ids:
        return {}

    grid_cfg = cfg.get("sensitivity_grid", {})
    speeds = [float(s) for s in grid_cfg.get("miles_per_day", [300.0, 500.0, 800.0])]
    all_rates = [
        float(r)
        for r in grid_cfg.get("freight_rate_usd_per_unit_mile", [0.0, 0.0001, 0.0003, 0.0005])
    ]
    positive_rates = [r for r in all_rates if r > 0.0] or [0.0001]

    current_fid = str(sub["current_factory_id"].iloc[0])
    cost_indices = cfg["factory_cost_index"]
    c_idx_cur = float(cost_indices.get(current_fid, 1.0))

    units = sub["units"].to_numpy(dtype=float)
    total_units = float(units.sum())
    unit_cost = sub["cost"].to_numpy(dtype=float) / units
    d_cur = sub["distance_mi"].to_numpy(dtype=float)
    base_days = sub["ship_mode"].map(baselines).to_numpy(dtype=float)
    cur_days_w = float(np.sum(base_days * units) / total_units)
    dest_lat = sub["dest_lat"].to_numpy(dtype=float)
    dest_lon = sub["dest_lon"].to_numpy(dtype=float)

    # Precompute distances per candidate factory
    cand_dists: dict[str, np.ndarray] = {}
    for fid in candidate_factory_ids:
        cand_dists[fid] = haversine_miles(
            float(fac_indexed.loc[fid, "lat"]),
            float(fac_indexed.loc[fid, "lon"]),
            dest_lat,
            dest_lon,
        )

    profits_by_fid: dict[str, list[float]] = {fid: [] for fid in candidate_factory_ids}
    top_factories: set[str] = set()

    for spd in speeds:
        days_saved_by_fid: dict[str, float] = {}
        for fid in candidate_factory_ids:
            est_d = estimate_line_days(base_days, d_cur, cand_dists[fid], spd)
            days_saved_by_fid[fid] = cur_days_w - float(np.sum(est_d * units) / total_units)

        for rate in positive_rates:
            profit_by_fid: dict[str, float] = {}
            for fid in candidate_factory_ids:
                p_val = float(
                    np.sum(
                        estimate_line_profit_change(
                            units=units,
                            unit_cost=unit_cost,
                            dist_current_mi=d_cur,
                            dist_candidate_mi=cand_dists[fid],
                            cost_index_current=c_idx_cur,
                            cost_index_candidate=float(cost_indices.get(fid, 1.0)),
                            freight_rate_usd_per_unit_mile=rate,
                        )
                    )
                )
                profit_by_fid[fid] = p_val
                profits_by_fid[fid].append(p_val)

            if len(candidate_factory_ids) > 1:
                best_fid = max(
                    candidate_factory_ids,
                    key=lambda f: (profit_by_fid[f], days_saved_by_fid[f], f),
                )
                top_factories.add(best_fid)

    rank_flipped = len(top_factories) > 1
    out: dict[str, bool] = {}
    for fid in candidate_factory_ids:
        vals = profits_by_fid[fid]
        sign_flipped = bool(min(vals) < 0.0 < max(vals)) if vals else False
        out[fid] = bool(sign_flipped or rank_flipped)
    return out


def assess_risk(
    scenarios: pd.DataFrame,
    assumptions: dict[str, Any] | None = None,
    orders: pd.DataFrame | None = None,
    factories: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
    filters: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Attach risk flags, high-risk indicator, sensitivity stability, and confidence score."""
    if scenarios.empty:
        return scenarios.copy()

    cfg = _merge_assumptions(assumptions)
    all_orders = orders if orders is not None else load_processed_orders()
    fac_df = factories if factories is not None else load_factories()
    fac_indexed = fac_df.set_index("factory_id")
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    min_support = int(cfg.get("min_support_lines", 30))
    cap_verified = bool(cfg.get("capability_verified", False))
    a2_validated = bool(cfg.get("transit_assumption_validated", False))

    df = scenarios.copy()
    flip_cache: dict[str, dict[str, bool]] = {}

    for pid, grp in df.groupby("product_id"):
        active_filters = dict(filters or {})
        active_filters["product_id"] = str(pid)
        sub = filter_orders(all_orders, active_filters)
        feasible_cands = grp.loc[grp["feasible"] & (~grp["is_current"]), "factory_id"].tolist()
        flip_cache[str(pid)] = _speed_rate_flip_by_product(
            product_id=str(pid),
            candidate_factory_ids=[str(f) for f in feasible_cands],
            sub=sub,
            fac_indexed=fac_indexed,
            baselines=baselines,
            cfg=cfg,
        )

    confidences: list[float] = []
    confidence_labels: list[str] = []
    profit_stabilities: list[float] = []
    risk_levels: list[str] = []
    risk_flags_col: list[list[str]] = []
    risk_summary_col: list[str] = []

    for row in df.itertuples(index=False):
        pid = str(row.product_id)
        fid = str(row.factory_id)
        is_current = bool(row.is_current)
        feasible = bool(row.feasible)
        lines = int(row.order_lines)
        profit_delta = float(row.profit_change_usd)
        reason = str(row.reason)

        flags: list[str] = []
        high_risk_reasons: list[str] = []

        if lines < min_support:
            flags.append("low_support")
            high_risk_reasons.append(f"low_support (<{min_support} lines)")

        if not is_current:
            if profit_delta < 0.0:
                flags.append("negative_profit")
                high_risk_reasons.append("negative_profit")
            if not feasible and "Exceeds capacity cap" in reason:
                flags.append("exceeds_capacity")
                high_risk_reasons.append("exceeds_capacity")
            if not feasible and "Incompatible division" in reason:
                flags.append("incompatible_division")
            if flip_cache.get(pid, {}).get(fid, False):
                flags.append("sensitivity_flip")
                high_risk_reasons.append("sensitivity_flip")
            if not cap_verified:
                flags.append("capability_unverified")

        if is_current:
            stability = 1.0
            profit_stab = 1.0
        else:
            active_filters = dict(filters or {})
            active_filters["product_id"] = pid
            grid = sensitivity_grid(
                product_id=pid,
                candidate_factory_id=fid,
                filters=active_filters,
                assumptions=cfg,
                orders=all_orders,
                factories=fac_df,
                model_artifact=art,
            )
            if grid.empty:
                stability = 0.0
                profit_stab = 0.0
            else:
                stability = float(grid["beneficial"].mean())
                profit_stab = float((grid["profit_change_usd"] >= 0.0).mean())

        if not feasible:
            feasibility_term = 0.0
        elif cap_verified:
            feasibility_term = 1.0
        else:
            feasibility_term = 0.5

        support_term = min(1.0, lines / 100.0)
        raw_conf = 0.4 * support_term + 0.4 * stability + 0.2 * feasibility_term

        if raw_conf >= 0.75:
            label = "High"
        elif raw_conf >= 0.50:
            label = "Medium"
        else:
            label = "Low"

        if not a2_validated and label == "High":
            label = "Medium"

        if high_risk_reasons:
            risk_level = "High"
        elif not is_current and (not cap_verified or not a2_validated or not feasible):
            risk_level = "Medium"
        else:
            risk_level = "Low"

        confidences.append(round(float(raw_conf), 3))
        confidence_labels.append(label)
        profit_stabilities.append(round(float(profit_stab), 3))
        risk_levels.append(risk_level)
        risk_flags_col.append(flags)
        risk_summary_col.append(", ".join(flags) if flags else "None")

    df["confidence"] = confidences
    df["confidence_label"] = confidence_labels
    df["profit_impact_stability"] = profit_stabilities
    df["risk_level"] = risk_levels
    df["risk_flags"] = risk_flags_col
    df["risk_flags_str"] = risk_summary_col
    return df
