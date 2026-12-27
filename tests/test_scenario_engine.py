"""Phase 4 tests for transit, profit, feasibility, dual-sourcing, and sensitivity."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from nassau.config import PROCESSED_ORDERS_PATH, load_assumptions
from nassau.data.load import load_factories
from nassau.engine.scenario import (
    sensitivity_grid,
    simulate,
    simulate_breakdown,
    simulate_dual_sourcing,
)
from nassau.engine.transit import estimate_line_days, estimate_line_profit_change
from nassau.features.geo import haversine_miles
from nassau.models.predict import get_ship_mode_baselines, load_model_artifact


def test_current_factory_shows_exact_zero_change() -> None:
    res = simulate("CHO-FUD-51000")
    assert len(res) == 5
    cur = res[res["is_current"]].iloc[0]
    assert cur["factory_id"] == "LON"
    assert bool(cur["feasible"]) is True
    assert cur["distance_change_pct"] == 0.0
    assert cur["days_change_pct"] == 0.0
    assert cur["profit_change_usd"] == 0.0
    assert cur["switching_cost_usd"] == 0.0


def test_hand_checked_fudge_mallows_example() -> None:
    orders = pd.read_parquet(PROCESSED_ORDERS_PATH)
    factories = load_factories()
    art = load_model_artifact()
    baselines = get_ship_mode_baselines(art)
    cfg = load_assumptions()

    sub = orders[orders["product_id"] == "CHO-FUD-51000"].copy()
    wck = factories.loc[factories["factory_id"] == "WCK"].iloc[0]

    d_cur = sub["distance_mi"].to_numpy()
    d_wck = haversine_miles(
        float(wck["lat"]),
        float(wck["lon"]),
        sub["dest_lat"].to_numpy(),
        sub["dest_lon"].to_numpy(),
    )
    units = sub["units"].to_numpy(dtype=float)
    unit_cost = sub["cost"].to_numpy(dtype=float) / units
    base_days = sub["ship_mode"].map(baselines).to_numpy(dtype=float)

    expected_dist = float(np.sum(d_wck * units) / np.sum(units))
    expected_days = float(
        np.sum(
            estimate_line_days(base_days, d_cur, d_wck, float(cfg["miles_per_day"]))
            * units
        )
        / np.sum(units)
    )
    expected_profit = float(
        np.sum(
            estimate_line_profit_change(
                units=units,
                unit_cost=unit_cost,
                dist_current_mi=d_cur,
                dist_candidate_mi=d_wck,
                cost_index_current=1.0,
                cost_index_candidate=1.0,
                freight_rate_usd_per_unit_mile=float(cfg["freight_rate_usd_per_unit_mile"]),
            )
        )
    )

    sim = simulate("CHO-FUD-51000", orders=orders, factories=factories, model_artifact=art)
    row = sim.loc[sim["factory_id"] == "WCK"].iloc[0]
    assert bool(row["feasible"]) is True
    assert row["distance_mi"] == pytest.approx(expected_dist, abs=0.01)
    assert row["est_days"] == pytest.approx(expected_days, abs=0.001)
    assert row["profit_change_usd"] == pytest.approx(expected_profit, abs=0.01)


def test_compatibility_and_capacity_filters() -> None:
    res = simulate("CHO-FUD-51000")
    sec = res.loc[res["factory_id"] == "SEC"].iloc[0]
    assert bool(sec["feasible"]) is False
    assert "Incompatible division" in sec["reason"]

    # Enable Chocolate at SEC -> should still fail due to 1.5x capacity cap
    override = {
        "compatibility": {
            "SEC": {"Chocolate": True, "Sugar": True, "Other": True}
        }
    }
    res_compat = simulate("CHO-FUD-51000", assumptions=override)
    sec_cap = res_compat.loc[res_compat["factory_id"] == "SEC"].iloc[0]
    assert bool(sec_cap["feasible"]) is False
    assert "Exceeds capacity cap" in sec_cap["reason"]


def test_same_day_only_omits_days_change_pct() -> None:
    res = simulate("CHO-MIL-31000", filters={"ship_modes": ["Same Day"]})
    assert len(res) == 5
    assert all(math.isnan(v) for v in res["days_change_pct"])


def test_empty_filter_returns_empty_dataframe() -> None:
    res = simulate("CHO-MIL-31000", filters={"regions": ["NonExistentRegion"]})
    assert res.empty
    res_empty_list = simulate("CHO-MIL-31000", filters={"regions": []})
    assert res_empty_list.empty


def test_sensitivity_grid_and_breakdown_and_dual_sourcing() -> None:
    grid = sensitivity_grid("CHO-FUD-51000", "WCK")
    assert len(grid) == 60
    assert {"miles_per_day", "freight_rate_usd_per_unit_mile", "candidate_cost_index", "beneficial"}.issubset(
        grid.columns
    )

    bd_region = simulate_breakdown("CHO-FUD-51000", "WCK", group_by="region")
    assert set(bd_region["region"]) == {"Pacific", "Atlantic", "Interior", "Gulf"}

    dual = simulate_dual_sourcing("CHO-MIL-31000", ("LON", "WCK"))
    assert bool(dual["feasible"]) is True
    assert dual["distance_reduction_pct"] > 40.0
    assert sum(s["assigned_units"] for s in dual["splits"]) == dual["units"]


def test_simulate_is_deterministic() -> None:
    r1 = simulate("CHO-SCR-58000").drop(columns=["risk_flags"])
    r2 = simulate("CHO-SCR-58000").drop(columns=["risk_flags"])
    pd.testing.assert_frame_equal(r1, r2)
