"""Nassau Candy Factory Reallocation & Shipping Optimization Dashboard — Home."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import streamlit as st

st.set_page_config(
    page_title="Nassau Candy Optimization",
    page_icon="🍫",
    layout="wide",
)

from app.components.assumption_strip import render_assumption_strip
from app.components.data_loader import (
    ensure_model_or_stop,
    get_clusters,
    get_factories,
    get_orders,
)
from app.components.filters import render_sidebar
from app.components.kpi_cards import render_kpi_cards
from app.components.theme import (
    fmt_miles,
    fmt_pct_change,
    fmt_usd_delta,
    risk_badge,
)
from nassau.engine.optimize import (
    compute_recommendation_kpis,
    evaluate_all_scenarios,
    recommend,
    recommend_dual_sourcing,
)
from nassau.engine.transit import filter_orders

st.title("Nassau Candy Factory Reallocation & Shipping Optimizer")

art = ensure_model_or_stop()
orders = get_orders()
factories = get_factories()

filters, weight, assumptions = render_sidebar(allow_all_products=True)
render_assumption_strip(assumptions)

st.markdown(
    "This decision-support tool compares shipping distances, **estimated** order-to-ship days, "
    "and **estimated** profit effects if products are manufactured at different Nassau Candy factories."
)

filtered_orders = filter_orders(orders, filters)
if filtered_orders.empty:
    st.warning("No orders match these filters. Widen the region or ship mode.")
    st.stop()

all_scenarios = evaluate_all_scenarios(
    filters=filters,
    assumptions=assumptions,
    orders=orders,
    factories=factories,
    model_artifact=art,
)
kpis = compute_recommendation_kpis(filtered_orders, all_scenarios, assumptions=assumptions)
top_recs = recommend(
    filters=filters,
    weight=weight,
    top_n=3,
    assumptions=assumptions,
    orders=orders,
    factories=factories,
    model_artifact=art,
)

cur_dist = float(
    (filtered_orders["distance_mi"] * filtered_orders["units"]).sum()
    / filtered_orders["units"].sum()
)

render_kpi_cards(
    [
        {"label": "Products in view", "value": f"{kpis['total_products']}"},
        {"label": "Total units (measured)", "value": f"{kpis['total_units']:,}"},
        {"label": "Current avg distance (measured)", "value": fmt_miles(cur_dist)},
        {
            "label": "Coverage (feasible move)",
            "value": f"{kpis['covered_products']}/{kpis['total_products']} ({kpis['recommendation_coverage_units_pct']:.1f}% units)",
        },
    ]
)

col_left, col_right = st.columns([3, 2], gap="large")

with col_left:
    st.subheader("Top three single-factory moves")
    if top_recs.empty:
        st.info("No feasible move beats the current assignment under these settings.")
    else:
        st.caption("Each move is evaluated on its own. Gains do not add up.")
        disp = top_recs.loc[
            :,
            [
                "rank",
                "product_name",
                "move",
                "distance_change_pct",
                "days_change_pct",
                "profit_change_usd",
                "confidence_label",
                "risk_level",
            ],
        ].copy()
        disp["distance_change_pct"] = disp["distance_change_pct"].map(fmt_pct_change)
        disp["days_change_pct"] = disp["days_change_pct"].map(fmt_pct_change)
        disp["profit_change_usd"] = disp["profit_change_usd"].map(fmt_usd_delta)
        disp["risk_level"] = disp["risk_level"].map(risk_badge)
        disp.columns = [
            "#",
            "Product",
            "Move",
            "Distance Δ",
            "Est. time Δ",
            "Est. profit Δ",
            "Confidence",
            "Risk",
        ]
        st.dataframe(disp, width="stretch", hide_index=True)

    dual_top = recommend_dual_sourcing(
        filters=filters,
        weight=weight,
        top_n=3,
        assumptions=assumptions,
        orders=orders,
        factories=factories,
        model_artifact=art,
    )
    if not dual_top.empty:
        st.subheader("Regional dual-sourcing highlight")
        st.caption(
            "Producing a product at two compatible factories and shipping each order from the nearer plant."
        )
        d_disp = dual_top.loc[
            :,
            [
                "product_name",
                "factory_pair",
                "split_summary",
                "distance_change_pct",
                "days_change_pct",
                "profit_change_usd",
            ],
        ].copy()
        d_disp["distance_change_pct"] = d_disp["distance_change_pct"].map(fmt_pct_change)
        d_disp["days_change_pct"] = d_disp["days_change_pct"].map(fmt_pct_change)
        d_disp["profit_change_usd"] = d_disp["profit_change_usd"].map(fmt_usd_delta)
        d_disp.columns = [
            "Product",
            "Factory pair",
            "Volume split",
            "Distance Δ",
            "Est. time Δ",
            "Est. profit Δ",
        ]
        st.dataframe(d_disp, width="stretch", hide_index=True)

with col_right:
    st.subheader("What the data can't tell us")
    st.warning(
        "**Measured vs. Estimated:** Straight-line distances and learned ship-mode dispatch times come from data. "
        "Any change in days to ship or profit rests on the editable assumptions in the sidebar."
    )
    st.markdown(
        """
- **Date offset (A1):** Raw ship dates sit years after order dates (`904–1,642` days). Corrected order-to-ship delay (`0–7` days for 10,190 of 10,194 rows) is an unconfirmed assumption.
- **No distance signal in delay:** Ship date records factory dispatch, not delivery arrival. Distance and factory location show virtually zero relationship with historical dispatch delay, so transit time changes are **Estimated** from assumed travel speed (`mi/day`).
- **Missing plant & cost inputs:** Freight rates, factory cost differences, capacity limits, and whether a plant can physically make another division's products are not in the order file.
- **Product concentration:** Chocolate represents `96.6%` of order lines (`9,844` rows); `7` Sugar/Other products have `10` order lines or fewer and carry low-support warnings.
        """
    )

    clusters = get_clusters()
    if not clusters.empty:
        st.subheader("Route group overview")
        cl_sum = clusters.groupby(["cluster_name", "cluster_description"], as_index=False).agg(
            Routes=("route_label", "count"),
            Units=("units", "sum"),
        )
        cl_sum.columns = ["Route group", "Description", "Routes", "Units"]
        st.dataframe(cl_sum, width="stretch", hide_index=True)
