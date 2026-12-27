"""Phase 1 tests reproducing verified data facts and checking pipeline invariants."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from nassau.config import PROCESSED_ORDERS_PATH, PROJECT_ROOT, PUBLIC_ORDERS_PATH
from nassau.data.clean import clean_orders
from nassau.data.load import (
    load_factories,
    load_orders,
    load_processed_orders,
    load_products,
    load_state_centroids,
)
from nassau.data.validate import validate_orders
from nassau.features.build import build_aggregated_orders, build_processed_orders
from nassau.features.geo import add_distances, haversine_miles


def test_raw_orders_reproduce_memory_facts() -> None:
    raw = load_orders()
    products = load_products()
    centroids = load_state_centroids()
    validate_orders(raw, products=products, centroids=centroids)

    cleaned = clean_orders(raw)
    assert len(cleaned) == 10194
    assert cleaned["order_id"].nunique() == 8549
    assert cleaned["product_id"].nunique() == 15
    assert cleaned["sales"].sum() == pytest.approx(141783.63, abs=0.01)
    assert cleaned["gross_profit"].sum() == pytest.approx(93442.80, abs=0.01)
    assert cleaned["cost"].sum() == pytest.approx(48340.83, abs=0.01)
    assert int(cleaned["units"].sum()) == 38654

    assert cleaned["country"].value_counts().to_dict() == {
        "United States": 9994,
        "Canada": 200,
    }
    assert cleaned[["country", "state_province"]].drop_duplicates().shape[0] == 59
    assert cleaned["region"].value_counts().to_dict() == {
        "Pacific": 3253,
        "Atlantic": 2986,
        "Interior": 2335,
        "Gulf": 1620,
    }
    assert cleaned["ship_mode"].value_counts().to_dict() == {
        "Standard Class": 6120,
        "Second Class": 1979,
        "First Class": 1548,
        "Same Day": 547,
    }
    assert cleaned["division"].value_counts().to_dict() == {
        "Chocolate": 9844,
        "Other": 310,
        "Sugar": 40,
    }

    assert int((~cleaned["lead_flag"]).sum()) == 10190
    assert int(cleaned["lead_flag"].sum()) == 4
    assert cleaned["raw_lead_days"].min() == 904
    assert cleaned["raw_lead_days"].max() == 1642

    us_codes = cleaned.loc[cleaned["country"] == "United States", "postal_code"]
    ca_codes = cleaned.loc[cleaned["country"] == "Canada", "postal_code"]
    assert (us_codes.str.len() == 5).all()
    assert (ca_codes.str.len() == 3).all()

    raw_us_4digit = raw.loc[
        (raw["Country/Region"] == "United States")
        & (raw["Postal Code"].str.strip().str.len() == 4)
    ]
    assert len(raw_us_4digit) == 449


def test_date_correction_handles_leap_day_fallback() -> None:
    sample = load_orders().iloc[:1].copy()
    sample.loc[:, "Order ID"] = "US-2021-999999-CHO-MIL-31000"
    sample.loc[:, "Order Date"] = "29-02-2024"
    sample.loc[:, "Ship Date"] = "23-08-2026"
    cleaned = clean_orders(sample)
    assert cleaned["corrected_order_date"].iloc[0] == pd.Timestamp("2021-02-28")
    assert cleaned["corrected_ship_date"].iloc[0] == pd.Timestamp("2021-03-02")
    assert int(cleaned["lead_days"].iloc[0]) == 2


def test_validation_rejects_bad_inputs() -> None:
    raw = load_orders().iloc[:10].copy()
    products = load_products()
    centroids = load_state_centroids()

    bad_cols = raw.drop(columns=["Cost"])
    with pytest.raises(ValueError, match="18 columns"):
        validate_orders(bad_cols, products=products, centroids=centroids)

    dup_row = raw.copy()
    dup_row.iloc[1, dup_row.columns.get_loc("Row ID")] = dup_row.iloc[0]["Row ID"]
    with pytest.raises(ValueError, match="Duplicate Row ID"):
        validate_orders(dup_row, products=products, centroids=centroids)

    bad_date = raw.copy()
    bad_date.iloc[0, bad_date.columns.get_loc("Order Date")] = "2024-01-03"
    with pytest.raises(ValueError, match="%d-%m-%Y"):
        validate_orders(bad_date, products=products, centroids=centroids)

    bad_profit = raw.copy()
    bad_profit.iloc[0, bad_profit.columns.get_loc("Gross Profit")] += 1.0
    with pytest.raises(ValueError, match="Gross Profit"):
        validate_orders(bad_profit, products=products, centroids=centroids)

    bad_prod = raw.copy()
    bad_prod.iloc[0, bad_prod.columns.get_loc("Product ID")] = "UNKNOWN-001"
    with pytest.raises(ValueError, match="Unknown Product IDs"):
        validate_orders(bad_prod, products=products, centroids=centroids)

    bad_state = raw.copy()
    bad_state.iloc[0, bad_state.columns.get_loc("State/Province")] = "Atlantis"
    with pytest.raises(ValueError, match="Unmatched State/Province"):
        validate_orders(bad_state, products=products, centroids=centroids)


def test_haversine_properties() -> None:
    assert haversine_miles(32.88, -111.76, 32.88, -111.76) == pytest.approx(0.0, abs=1e-9)
    d_ab = haversine_miles(40.7128, -74.0060, 34.0522, -118.2437)
    d_ba = haversine_miles(34.0522, -118.2437, 40.7128, -74.0060)
    assert d_ab == pytest.approx(d_ba, abs=1e-9)
    assert 2435.0 <= d_ab <= 2455.0


def test_processed_parquet_and_distances(tmp_path: Path) -> None:
    out_file = tmp_path / "orders.parquet"
    df = build_processed_orders(output_path=out_file)
    assert out_file.exists()
    assert len(df) == 10194
    assert df["distance_mi"].notna().all()
    assert (df["distance_mi"] > 0).all()

    for forbidden in ("customer_id", "city", "postal_code"):
        assert forbidden not in df.columns

    # Verify unit-weighted average distance matches preliminary memory.md range (~1,235 mi)
    weighted_mean = (df["distance_mi"] * df["units"]).sum() / df["units"].sum()
    assert 1200.0 <= weighted_mean <= 1270.0


def test_src_never_imports_streamlit() -> None:
    src_root = PROJECT_ROOT / "src"
    for py_file in src_root.rglob("*.py"):
        text = py_file.read_text(encoding="utf-8")
        assert "import streamlit" not in text
        assert "from streamlit" not in text


def test_add_distances_joins_on_product_id() -> None:
    raw = load_orders()
    cleaned = clean_orders(raw)
    scrum = cleaned[cleaned["product_id"] == "CHO-SCR-58000"].copy()
    scrum["product_name"] = "Corrupted Name Without Match"
    featured = add_distances(scrum, load_factories(), load_state_centroids())
    assert (featured["current_factory_id"] == "LON").all()
    assert featured["distance_mi"].notna().all()


def test_public_aggregated_orders_matches_processed_and_strips_keys(tmp_path: Path) -> None:
    from nassau.clustering.routes import build_route_features
    from nassau.engine.optimize import recommend
    from nassau.engine.scenario import simulate

    processed = load_processed_orders(PROCESSED_ORDERS_PATH)
    agg_path = tmp_path / "orders_agg.parquet"
    agg = build_aggregated_orders(processed, output_path=agg_path)
    assert agg_path.exists()
    assert PUBLIC_ORDERS_PATH.exists()

    for forbidden in (
        "row_id",
        "order_id",
        "order_id_year",
        "order_date",
        "ship_date",
        "customer_id",
        "city",
        "postal_code",
    ):
        assert forbidden not in agg.columns

    assert int(agg["order_lines"].sum()) == 10194
    assert int(agg["units"].sum()) == 38654

    sim_raw = simulate("CHO-FUD-51000", orders=processed).drop(columns=["risk_flags"])
    sim_agg = simulate("CHO-FUD-51000", orders=agg).drop(columns=["risk_flags"])
    pd.testing.assert_frame_equal(sim_raw, sim_agg)

    rec_raw = recommend(top_n=10, orders=processed).drop(columns=["risk_flags"])
    rec_agg = recommend(top_n=10, orders=agg).drop(columns=["risk_flags"])
    pd.testing.assert_frame_equal(rec_raw, rec_agg)

    r_raw = build_route_features(processed)
    r_agg = build_route_features(agg)
    pd.testing.assert_frame_equal(r_raw, r_agg)
