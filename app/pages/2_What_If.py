"""Page 2: What-If Scenario Analysis & Sensitivity (FR-04, FR-09, FR-11)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="What-If Scenario Analysis", page_icon="🔀", layout="wide")

from app.components.assumption_strip import render_assumption_strip
from app.components.data_loader import ensure_model_or_stop, get_factories, get_orders
from app.components.filters import render_sidebar
from app.components.kpi_cards import render_kpi_cards
from app.components.theme import (
    TOKENS,
    fmt_days,
    fmt_miles,
    fmt_pct_change,
    fmt_usd,
    fmt_usd_delta,
)
from nassau.engine.scenario import (
    list_dual_sourcing_pairs,
    sensitivity_grid,
    simulate,
    simulate_breakdown,
    simulate_dual_sourcing,
)
from nassau.engine.transit import filter_orders

st.title("What-If Scenario Analysis")

art = ensure_model_or_stop()
orders = get_orders()
factories = get_factories()

filters, _, assumptions = render_sidebar(allow_all_products=False)
render_assumption_strip(assumptions)

product_id = filters["product_id"]
filtered = filter_orders(orders, filters)

if filtered.empty:
    st.warning("No orders match these filters. Widen the region or ship mode.")
    st.stop()

sim_df = simulate(
    product_id=product_id,
    filters=filters,
    assumptions=assumptions,
    orders=orders,
    factories=factories,
    model_artifact=art,
)

product_name = str(sim_df["product_name"].iloc[0])
current_row = sim_df.loc[sim_df["is_current"]].iloc[0]
current_fid = str(current_row["factory_id"])
only_same_day = bool((filtered["ship_mode"] == "Same Day").all())

if int(current_row["order_lines"]) < int(assumptions.get("min_support_lines", 30)):
    st.warning(f"Only {int(current_row['order_lines'])} order lines. Treat as indicative.")
if only_same_day:
    st.info("Same Day orders already leave within a day, so time change isn't shown.")

mode_choice = st.radio(
    "Scenario type",
    options=["Single factory move", "Regional dual-sourcing pair"],
    horizontal=True,
)

fac_names = dict(zip(factories["factory_id"], factories["name"]))

if mode_choice == "Single factory move":
    alt_fids = [str(f) for f in sim_df["factory_id"] if str(f) != current_fid]
    preselect = st.session_state.get("proposed_factory_id")
    default_fid = preselect if preselect in alt_fids else alt_fids[0]
    proposed_fid = st.selectbox(
        "Proposed factory",
        options=alt_fids,
        index=alt_fids.index(default_fid),
        format_func=lambda f: f"{fac_names[f]} ({f})",
    )
    prop_row = sim_df.loc[sim_df["factory_id"] == proposed_fid].iloc[0]

    feas_txt = "Feasible" if prop_row["feasible"] else f"Infeasible ({prop_row['reason']})"
    st.subheader(
        f"Moving {product_name} from {current_row['factory_name']} to {prop_row['factory_name']}: {feas_txt}."
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**Current: {current_row['factory_name']} ({current_fid})**")
        render_kpi_cards(
            [
                {"label": "Distance (measured)", "value": fmt_miles(float(current_row["distance_mi"]))},
                {"label": "Est. days to ship", "value": fmt_days(float(current_row["est_days"]))},
                {"label": "Order lines / units", "value": f"{int(current_row['order_lines']):,} / {int(current_row['units']):,}"},
            ]
        )
    with c2:
        st.markdown(f"**Proposed: {prop_row['factory_name']} ({proposed_fid})**")
        render_kpi_cards(
            [
                {
                    "label": "Distance (measured)",
                    "value": fmt_miles(float(prop_row["distance_mi"])),
                    "delta": fmt_pct_change(float(prop_row["distance_change_pct"])),
                    "delta_color": "inverse",
                },
                {
                    "label": "Est. days to ship",
                    "value": fmt_days(float(prop_row["est_days"])),
                    "delta": None
                    if only_same_day
                    else fmt_pct_change(float(prop_row["days_change_pct"])),
                    "delta_color": "inverse",
                },
                {
                    "label": "Est. profit change",
                    "value": fmt_usd_delta(float(prop_row["profit_change_usd"])),
                    "delta": f"Switch cost: {fmt_usd(float(prop_row['switching_cost_usd']))}",
                    "delta_color": "off",
                },
            ]
        )

    col_r, col_m = st.columns(2)
    for col_box, grp_col, title_txt in (
        (col_r, "region", "By region"),
        (col_m, "ship_mode", "By ship mode"),
    ):
        with col_box:
            st.markdown(f"**{title_txt}**")
            bd = simulate_breakdown(
                product_id=product_id,
                candidate_factory_id=proposed_fid,
                group_by=grp_col,
                filters=filters,
                assumptions=assumptions,
                orders=orders,
                factories=factories,
                model_artifact=art,
            )
            if not bd.empty:
                fig = go.Figure()
                fig.add_trace(
                    go.Bar(
                        name=f"Current ({current_fid})",
                        x=bd[grp_col],
                        y=bd["current_distance_mi"],
                        marker_color=TOKENS["current"],
                    )
                )
                fig.add_trace(
                    go.Bar(
                        name=f"Proposed ({proposed_fid})",
                        x=bd[grp_col],
                        y=bd["distance_mi"],
                        marker_color=TOKENS["proposed"],
                    )
                )
                fig.update_layout(
                    barmode="group",
                    yaxis_title="Unit-weighted distance (mi)",
                    height=320,
                    margin=dict(l=10, r=10, t=20, b=10),
                )
                st.plotly_chart(fig, width="stretch")

                tbl = bd.loc[
                    :,
                    [
                        grp_col,
                        "units",
                        "current_distance_mi",
                        "distance_mi",
                        "current_est_days",
                        "est_days",
                        "profit_change_usd",
                    ],
                ].copy()
                tbl.columns = [
                    title_txt.replace("By ", "").title(),
                    "Units",
                    "Current dist (mi)",
                    "Proposed dist (mi)",
                    "Current Est. days",
                    "Proposed Est. days",
                    "Est. profit Δ (USD)",
                ]
                st.dataframe(tbl, width="stretch", hide_index=True)

    st.subheader("Sensitivity: does the gain hold across speeds and freight rates?")
    grid = sensitivity_grid(
        product_id=product_id,
        candidate_factory_id=proposed_fid,
        filters=filters,
        assumptions=assumptions,
        orders=orders,
        factories=factories,
        model_artifact=art,
    )
    if not grid.empty:
        profit_stab = float((grid["profit_change_usd"] >= 0.0).mean()) * 100.0
        st.caption(
            f"Profit Impact Stability across all {len(grid)} tested speed, freight-rate, and cost-index points: {profit_stab:.1f}%."
        )
        cur_c_idx = float(assumptions["factory_cost_index"].get(proposed_fid, 1.0))
        nearest_idx = float(
            min(
                grid["candidate_cost_index"].unique(),
                key=lambda x: abs(float(x) - cur_c_idx),
            )
        )
        slice_grid = grid.loc[grid["candidate_cost_index"] == nearest_idx].copy()
        piv = slice_grid.pivot(
            index="miles_per_day",
            columns="freight_rate_usd_per_unit_mile",
            values="profit_change_usd",
        )
        fig_hm = px.imshow(
            piv,
            text_auto="$.2f",
            aspect="auto",
            color_continuous_scale=["#B42318", "#F3F4F6", "#0F766E"],
            color_continuous_midpoint=0.0,
            labels={
                "x": "Freight rate ($/unit-mile)",
                "y": "Est. transit speed (mi/day)",
                "color": "Est. profit Δ ($)",
            },
            title=f"Est. profit change ($) at candidate cost index {nearest_idx:.2f}",
        )
        st.plotly_chart(fig_hm, width="stretch")
        with st.expander("Full sensitivity grid table", expanded=False):
            st.dataframe(grid, width="stretch", hide_index=True)

else:
    pairs = list_dual_sourcing_pairs(factories["factory_id"].tolist())
    default_pair = ("LON", "WCK") if ("LON", "WCK") in pairs else pairs[0]
    selected_pair = st.selectbox(
        "Dual-sourcing factory pair (orders assigned to the nearer factory)",
        options=pairs,
        index=pairs.index(default_pair),
        format_func=lambda p: f"{fac_names[p[0]]} ({p[0]}) + {fac_names[p[1]]} ({p[1]})",
    )
    dual = simulate_dual_sourcing(
        product_id=product_id,
        factory_pair=selected_pair,
        filters=filters,
        assumptions=assumptions,
        orders=orders,
        factories=factories,
        model_artifact=art,
    )
    status_txt = "Feasible" if dual["feasible"] else f"Infeasible ({dual['reason']})"
    st.subheader(
        f"Dual-sourcing {product_name} across {dual['factory_pair']}: {status_txt}."
    )
    render_kpi_cards(
        [
            {"label": "Current distance (measured)", "value": fmt_miles(dual["current_distance_mi"])},
            {
                "label": "Dual-source distance (measured)",
                "value": fmt_miles(dual["distance_mi"]),
                "delta": fmt_pct_change(dual["distance_change_pct"]),
                "delta_color": "inverse",
            },
            {
                "label": "Est. days to ship",
                "value": fmt_days(dual["est_days"]),
                "delta": None if only_same_day else fmt_pct_change(dual["days_change_pct"]),
                "delta_color": "inverse",
            },
            {"label": "Est. profit change", "value": fmt_usd_delta(dual["profit_change_usd"])},
        ]
    )

    split_df = pd.DataFrame(dual["splits"])
    fig_split = px.bar(
        split_df,
        x="factory_name",
        y="assigned_units",
        text="unit_share_pct",
        color="factory_id",
        title="Volume split across the two factories (each customer served from the nearer plant)",
        labels={"factory_name": "Factory", "assigned_units": "Assigned units"},
    )
    fig_split.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    st.plotly_chart(fig_split, width="stretch")
    st.dataframe(
        split_df.rename(
            columns={
                "factory_id": "Factory ID",
                "factory_name": "Factory",
                "assigned_units": "Assigned units",
                "unit_share_pct": "Share (%)",
                "proposed_factory_units": "Total proposed factory units",
                "capacity_cap_units": "Capacity cap (units)",
            }
        ),
        width="stretch",
        hide_index=True,
    )
