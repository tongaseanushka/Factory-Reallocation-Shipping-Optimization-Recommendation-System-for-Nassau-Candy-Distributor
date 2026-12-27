"""Page 3: Recommendation Dashboard & Route Clusters (FR-05, FR-09, FR-10)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import streamlit as st

st.set_page_config(page_title="Recommendation Dashboard", page_icon="📋", layout="wide")

from app.components.assumption_strip import render_assumption_strip
from app.components.data_loader import (
    ensure_model_or_stop,
    get_clusters,
    get_factories,
    get_orders,
)
from app.components.filters import render_sidebar
from app.components.theme import fmt_pct_change, fmt_usd_delta, risk_badge
from nassau.clustering.routes import (
    get_high_volume_long_haul_region_products,
    get_high_volume_long_haul_routes,
    get_slow_routes,
)
from nassau.engine.optimize import recommend, recommend_dual_sourcing
from nassau.engine.transit import filter_orders

st.title("Recommendation Dashboard")

art = ensure_model_or_stop()
orders = get_orders()
factories = get_factories()

filters, weight, assumptions = render_sidebar(allow_all_products=True)
render_assumption_strip(assumptions)

filtered = filter_orders(orders, filters)
if filtered.empty:
    st.warning("No orders match these filters. Widen the region or ship mode.")
    st.stop()

top_n = st.slider("Number of recommendations shown", min_value=5, max_value=30, value=15, step=5)
recs = recommend(
    filters=filters,
    weight=weight,
    top_n=top_n,
    assumptions=assumptions,
    orders=orders,
    factories=factories,
    model_artifact=art,
)

if recs.empty:
    st.subheader("No feasible move beats the current assignment under these settings.")
else:
    top1 = recs.iloc[0]
    st.subheader(
        f"Top ranked move: {top1['product_name']} ({top1['move']}) cuts distance by "
        f"{abs(float(top1['distance_change_pct'])):.1f}% with Est. profit {fmt_usd_delta(float(top1['profit_change_usd']))}."
    )
    st.info("Each move is evaluated on its own. Gains do not add up.")

    disp = recs.loc[
        :,
        [
            "rank",
            "product_name",
            "move",
            "distance_change_pct",
            "days_change_pct",
            "profit_change_usd",
            "confidence",
            "confidence_label",
            "risk_level",
            "risk_flags_str",
        ],
    ].copy()
    disp["distance_change_pct"] = disp["distance_change_pct"].map(fmt_pct_change)
    disp["days_change_pct"] = disp["days_change_pct"].map(fmt_pct_change)
    disp["profit_change_usd"] = disp["profit_change_usd"].map(fmt_usd_delta)
    disp["Confidence"] = [
        f"{c:.2f} ({lbl})" for c, lbl in zip(disp["confidence"], disp["confidence_label"])
    ]
    disp["Risk"] = disp["risk_level"].map(risk_badge)

    view_df = disp.loc[
        :,
        [
            "rank",
            "product_name",
            "move",
            "distance_change_pct",
            "days_change_pct",
            "profit_change_usd",
            "Confidence",
            "Risk",
            "risk_flags_str",
        ],
    ]
    view_df.columns = [
        "#",
        "Product",
        "Move",
        "Distance Δ",
        "Est. time Δ",
        "Est. profit Δ",
        "Confidence",
        "Risk",
        "Flags",
    ]
    st.dataframe(view_df, width="stretch", hide_index=True)

    # Row selection to inspect in What-If + CSV Export with assumptions
    col_sel, col_btn, col_dl = st.columns([3, 2, 2])
    with col_sel:
        move_labels = [
            f"#{int(r.rank)} {r.product_name} ({r.move})" for r in recs.itertuples(index=False)
        ]
        chosen_idx = st.selectbox(
            "Select a recommendation to open in What-If",
            options=list(range(len(recs))),
            format_func=lambda i: move_labels[i],
        )
    with col_btn:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("Open in What-If", type="primary", width="stretch"):
            chosen = recs.iloc[int(chosen_idx)]
            st.session_state["selected_product_id"] = str(chosen["product_id"])
            st.session_state["proposed_factory_id"] = str(chosen["factory_id"])
            st.switch_page("pages/2_What_If.py")

    with col_dl:
        st.markdown("<br>", unsafe_allow_html=True)
        export_df = recs.loc[
            :,
            [
                "rank",
                "product_id",
                "product_name",
                "division",
                "current_factory_id",
                "factory_id",
                "move",
                "order_lines",
                "units",
                "distance_mi",
                "distance_change_pct",
                "est_days",
                "days_change_pct",
                "profit_change_usd",
                "switching_cost_usd",
                "confidence",
                "confidence_label",
                "risk_level",
                "risk_flags_str",
            ],
        ].copy()
        export_df["assumed_miles_per_day"] = float(assumptions["miles_per_day"])
        export_df["assumed_freight_rate_usd_per_unit_mile"] = float(
            assumptions["freight_rate_usd_per_unit_mile"]
        )
        export_df["assumed_capacity_cap_multiple"] = assumptions.get("capacity_cap_multiple")
        export_df["assumed_priority_weight"] = float(weight)
        export_df["assumed_capability_verified"] = bool(
            assumptions.get("capability_verified", False)
        )
        st.download_button(
            "Download CSV",
            data=export_df.to_csv(index=False).encode("utf-8"),
            file_name="nassau_recommendations.csv",
            mime="text/csv",
            width="stretch",
        )

st.markdown("---")
tab_dual, tab_clusters = st.tabs(
    ["Regional Dual-Sourcing Options", "Route & Product Groups"]
)

with tab_dual:
    dual = recommend_dual_sourcing(
        filters=filters,
        weight=weight,
        top_n=10,
        assumptions=assumptions,
        orders=orders,
        factories=factories,
        model_artifact=art,
    )
    if dual.empty:
        st.info("No feasible dual-sourcing pairs found under current filters and compatibility settings.")
    else:
        d_tbl = dual.loc[
            :,
            [
                "rank",
                "product_name",
                "factory_pair",
                "split_summary",
                "distance_change_pct",
                "days_change_pct",
                "profit_change_usd",
            ],
        ].copy()
        d_tbl["distance_change_pct"] = d_tbl["distance_change_pct"].map(fmt_pct_change)
        d_tbl["days_change_pct"] = d_tbl["days_change_pct"].map(fmt_pct_change)
        d_tbl["profit_change_usd"] = d_tbl["profit_change_usd"].map(fmt_usd_delta)
        d_tbl.columns = [
            "#",
            "Product",
            "Factory pair",
            "Volume split",
            "Distance Δ",
            "Est. time Δ",
            "Est. profit Δ",
        ]
        st.dataframe(d_tbl, width="stretch", hide_index=True)

with tab_clusters:
    clusters = get_clusters()
    if not clusters.empty:
        st.markdown("**Route groups (factory × state × ship mode)**")
        cl_summary = clusters.groupby(["cluster_name", "cluster_description"], as_index=False).agg(
            routes=("route_label", "count"),
            units=("units", "sum"),
            avg_distance_mi=("distance_mi", "mean"),
            avg_margin_pct=("gross_margin_pct", "mean"),
        )
        cl_summary["avg_distance_mi"] = cl_summary["avg_distance_mi"].round(0)
        cl_summary["avg_margin_pct"] = cl_summary["avg_margin_pct"].round(1)
        cl_summary.columns = [
            "Route group",
            "Summary",
            "Routes",
            "Units",
            "Avg distance (mi)",
            "Avg margin (%)",
        ]
        st.dataframe(cl_summary, width="stretch", hide_index=True)

        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown("**High-volume long-haul routes (haul intensity, not plant capacity)**")
            lh = get_high_volume_long_haul_routes(clusters, top_n=10).loc[
                :, ["route_label", "cluster_name", "units", "distance_mi", "unit_miles"]
            ]
            lh["distance_mi"] = lh["distance_mi"].round(0)
            lh["unit_miles"] = lh["unit_miles"].round(0)
            lh.columns = ["Route", "Group", "Units", "Distance (mi)", "Unit-miles"]
            st.dataframe(lh, width="stretch", hide_index=True)

        with c_right:
            st.markdown("**High-volume long-haul region × product pairs**")
            rp = get_high_volume_long_haul_region_products(filtered, top_n=10).loc[
                :,
                [
                    "region",
                    "product_name",
                    "current_factory_id",
                    "units",
                    "unit_weighted_dist_mi",
                    "gross_margin_pct",
                ],
            ]
            rp.columns = [
                "Region",
                "Product",
                "Factory",
                "Units",
                "Avg dist (mi)",
                "Margin (%)",
            ]
            st.dataframe(rp, width="stretch", hide_index=True)

        with st.expander("Routes with highest dispatch delay vs. ship-mode average", expanded=False):
            slow = get_slow_routes(clusters, min_lines=10, top_n=10).loc[
                :,
                [
                    "route_label",
                    "order_lines",
                    "mean_lead_days",
                    "ship_mode_baseline_days",
                    "residual_delay_days",
                ],
            ].copy()
            slow["mean_lead_days"] = slow["mean_lead_days"].round(2)
            slow["ship_mode_baseline_days"] = slow["ship_mode_baseline_days"].round(2)
            slow["residual_delay_days"] = slow["residual_delay_days"].round(2)
            slow.columns = [
                "Route",
                "Order lines",
                "Mean dispatch days",
                "Ship-mode avg days",
                "Diff vs. ship-mode avg (days)",
            ]
            st.dataframe(slow, width="stretch", hide_index=True)
