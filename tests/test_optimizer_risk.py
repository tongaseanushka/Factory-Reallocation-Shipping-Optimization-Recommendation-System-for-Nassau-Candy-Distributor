"""Phase 5 tests for optimizer ranking, risk flags, confidence cap, and dual-sourcing."""

from __future__ import annotations

import pandas as pd
import pytest

from nassau.config import PROCESSED_ORDERS_PATH
from nassau.engine.optimize import (
    compute_recommendation_kpis,
    evaluate_all_scenarios,
    recommend,
    recommend_dual_sourcing,
)
from nassau.engine.scenario import simulate


def test_no_infeasible_move_recommended() -> None:
    recs = recommend(weight=0.5, top_n=60)
    assert not recs.empty
    assert recs["feasible"].all()
    assert (~recs["is_current"]).all()
    assert (recs["score"] > 0).all()


def test_slider_changes_ranking_when_cost_indices_differ() -> None:
    diff_costs = {
        "factory_cost_index": {
            "LON": 1.00,
            "WCK": 1.12,
            "SGS": 1.00,
            "SEC": 1.05,
            "OTH": 0.85,
        }
    }
    speed_recs = recommend(weight=1.0, top_n=10, assumptions=diff_costs)
    profit_recs = recommend(weight=0.0, top_n=10, assumptions=diff_costs)

    assert not speed_recs.empty
    assert not profit_recs.empty
    speed_order = list(zip(speed_recs["product_id"], speed_recs["factory_id"]))
    profit_order = list(zip(profit_recs["product_id"], profit_recs["factory_id"]))
    assert speed_order != profit_order


def test_confidence_cap_and_capability_flags() -> None:
    sim_default = simulate("CHO-FUD-51000")
    wck_def = sim_default.loc[sim_default["factory_id"] == "WCK"].iloc[0]
    assert "capability_unverified" in wck_def["risk_flags"]
    assert wck_def["confidence_label"] in {"Low", "Medium"}

    # Even with capability_verified=True and high support, label stays capped at Medium if A2 unvalidated
    sim_cap = simulate(
        "CHO-FUD-51000",
        assumptions={
            "capability_verified": True,
            "transit_assumption_validated": False,
            "sensitivity_grid": {
                "miles_per_day": [500.0],
                "freight_rate_usd_per_unit_mile": [0.0001],
                "candidate_cost_index": [1.0],
            },
        },
    )
    wck_cap = sim_cap.loc[sim_cap["factory_id"] == "WCK"].iloc[0]
    assert "capability_unverified" not in wck_cap["risk_flags"]
    assert wck_cap["confidence"] >= 0.75
    assert wck_cap["confidence_label"] == "Medium"

    # Once A2 is also validated, High is unlocked
    sim_both = simulate(
        "CHO-FUD-51000",
        assumptions={
            "capability_verified": True,
            "transit_assumption_validated": True,
            "sensitivity_grid": {
                "miles_per_day": [500.0],
                "freight_rate_usd_per_unit_mile": [0.0001],
                "candidate_cost_index": [1.0],
            },
        },
    )
    wck_both = sim_both.loc[sim_both["factory_id"] == "WCK"].iloc[0]
    assert wck_both["confidence_label"] == "High"


def test_high_risk_flags_trigger_properly() -> None:
    # Low support product (Fun Dip has 3 rows < 30)
    small_sim = simulate("SUG-FUN-75000")
    assert all("low_support" in flags for flags in small_sim["risk_flags"])
    assert all(lvl == "High" for lvl in small_sim["risk_level"])

    # Negative profit move (WCK Milk Chocolate moved farther to LON)
    milk_sim = simulate("CHO-MIL-31000")
    lon_row = milk_sim.loc[milk_sim["factory_id"] == "LON"].iloc[0]
    assert lon_row["profit_change_usd"] < 0
    assert "negative_profit" in lon_row["risk_flags"]
    assert lon_row["risk_level"] == "High"


def test_dual_sourcing_recommendations_and_kpis() -> None:
    dual = recommend_dual_sourcing(top_n=10)
    assert not dual.empty
    choc_dual = dual[dual["division"] == "Chocolate"]
    assert not choc_dual.empty
    assert (choc_dual["distance_reduction_pct"] > 40.0).all()

    orders = pd.read_parquet(PROCESSED_ORDERS_PATH)
    all_scen = evaluate_all_scenarios()
    kpis = compute_recommendation_kpis(orders, all_scen)
    assert kpis["equal_cost_indices"] is True
    assert kpis["recommendation_coverage_products_pct"] > 0.0
    assert kpis["recommendation_coverage_units_pct"] > 90.0
