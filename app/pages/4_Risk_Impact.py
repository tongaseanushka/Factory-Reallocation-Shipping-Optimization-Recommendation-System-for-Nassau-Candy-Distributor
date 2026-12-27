"""Page 4: Risk & Impact Panel (FR-06)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Risk & Impact Panel", page_icon="⚠️", layout="wide")

from app.components.assumption_strip import render_assumption_strip
from app.components.data_loader import ensure_model_or_stop, get_factories, get_orders
from app.components.filters import render_sidebar
from app.components.kpi_cards import render_kpi_cards
from app.components.theme import TOKENS, fmt_pct_change, fmt_usd_delta, risk_badge
from nassau.engine.optimize import evaluate_all_scenarios
from nassau.engine.transit import filter_orders

st.title("Risk & Impact Panel")

art = ensure_model_or_stop()
orders = get_orders()
factories = get_factories()

filters, _, assumptions = render_sidebar(allow_all_products=True)
render_assumption_strip(assumptions)

filtered = filter_orders(orders, filters)
if filtered.empty:
    st.warning("No orders match these filters. Widen the region or ship mode.")
    st.stop()

all_scen = evaluate_all_scenarios(
    filters=filters,
    assumptions=assumptions,
    orders=orders,
    factories=factories,
    model_artifact=art,
)
non_current = all_scen.loc[~all_scen["is_current"]].copy()
non_current["move"] = non_current["current_factory_id"] + " -> " + non_current["factory_id"]

profit_alerts = non_current.loc[
    non_current["feasible"] & (non_current["profit_change_usd"] < 0)
].sort_values("profit_change_usd")
high_risk = non_current.loc[non_current["risk_level"] == "High"].copy()

st.subheader(
    f"{len(profit_alerts)} feasible move(s) carry negative Est. profit impact; "
    f"{len(high_risk)} candidate move(s) are flagged High Risk."
)

render_kpi_cards(
    [
        {"label": "Feasible profit alerts (Δ < $0)", "value": f"{len(profit_alerts)}"},
        {"label": "High-risk moves", "value": f"{len(high_risk)}"},
        {
            "label": "Infeasible moves",
            "value": f"{int((~non_current['feasible']).sum())}",
        },
        {
            "label": "Capability status",
            "value": "Verified"
            if assumptions.get("capability_verified", False)
            else "Unverified",
        },
    ]
)

st.markdown("### 1. Profit alerts (feasible moves with Est. profit loss)")
if profit_alerts.empty:
    st.success("No feasible move produces an estimated profit loss under current assumptions.")
else:
    pa = profit_alerts.loc[
        :,
        [
            "product_name",
            "move",
            "distance_change_pct",
            "profit_change_usd",
            "confidence_label",
            "risk_flags_str",
        ],
    ].copy()
    pa["distance_change_pct"] = pa["distance_change_pct"].map(fmt_pct_change)
    pa["profit_change_usd"] = pa["profit_change_usd"].map(fmt_usd_delta)
    pa.columns = [
        "Product",
        "Move",
        "Distance Δ",
        "Est. profit Δ",
        "Confidence",
        "Flags",
    ]
    st.dataframe(pa, width="stretch", hide_index=True)

st.markdown("### 2. High-risk moves grouped by reason")
if high_risk.empty:
    st.info("No moves are flagged High Risk under these settings.")
else:
    reason_counts = (
        high_risk.explode("risk_flags")
        .loc[lambda d: d["risk_flags"].isin(["low_support", "negative_profit", "exceeds_capacity", "sensitivity_flip"])]
        .groupby("risk_flags", as_index=False)
        .agg(moves=("move", "count"))
    )
    reason_labels = {
        "low_support": f"Low order support (<{int(assumptions.get('min_support_lines', 30))} lines)",
        "negative_profit": "Negative Est. profit impact (< $0)",
        "exceeds_capacity": "Exceeds factory capacity cap",
        "sensitivity_flip": "Profit sign or #1 rank flips across speeds/rates",
    }
    if not reason_counts.empty:
        reason_counts["Reason"] = reason_counts["risk_flags"].map(
            lambda r: reason_labels.get(r, r)
        )
        st.dataframe(
            reason_counts.loc[:, ["Reason", "moves"]].rename(columns={"moves": "Flagged moves"}),
            width="stretch",
            hide_index=True,
        )

    hr = high_risk.loc[
        :,
        [
            "product_name",
            "move",
            "feasible",
            "order_lines",
            "profit_change_usd",
            "confidence_label",
            "risk_level",
            "risk_flags_str",
        ],
    ].copy()
    hr["feasible"] = hr["feasible"].map(lambda x: "✓ Yes" if x else "✕ No")
    hr["profit_change_usd"] = hr["profit_change_usd"].map(fmt_usd_delta)
    hr["risk_level"] = hr["risk_level"].map(risk_badge)
    hr.columns = [
        "Product",
        "Move",
        "Feasible",
        "Order lines",
        "Est. profit Δ",
        "Confidence",
        "Risk",
        "Flags",
    ]
    st.dataframe(hr, width="stretch", hide_index=True)

st.markdown("### 3. Capacity use per factory (current vs. proposed single move)")
cur_fac_units = (
    orders.groupby(["current_factory_id", "current_factory_name"], as_index=False)["units"]
    .sum()
    .rename(columns={"current_factory_id": "factory_id", "current_factory_name": "factory_name", "units": "current_units"})
)

move_opts = non_current.sort_values(["feasible", "profit_change_usd"], ascending=[False, False])
if not move_opts.empty:
    move_labels = [
        f"{r.product_name}: {r.move} ({'Feasible' if r.feasible else r.reason})"
        for r in move_opts.itertuples(index=False)
    ]
    sel_idx = st.selectbox(
        "Inspect single-move capacity impact",
        options=list(range(len(move_opts))),
        format_func=lambda i: move_labels[i],
    )
    sel = move_opts.iloc[int(sel_idx)]

    cap_mult = assumptions.get("capacity_cap_multiple")
    cap_df = cur_fac_units.copy()
    cap_df["proposed_units"] = cap_df["current_units"].astype(float)
    moving_u = float(sel["units"])
    src_fid = str(sel["current_factory_id"])
    dst_fid = str(sel["factory_id"])
    cap_df.loc[cap_df["factory_id"] == src_fid, "proposed_units"] -= moving_u
    cap_df.loc[cap_df["factory_id"] == dst_fid, "proposed_units"] += moving_u
    cap_df["cap_units"] = (
        None if cap_mult is None else cap_df["current_units"].astype(float) * float(cap_mult)
    )

    fig_cap = go.Figure()
    fig_cap.add_trace(
        go.Bar(
            name="Current units",
            x=cap_df["factory_name"],
            y=cap_df["current_units"],
            marker_color=TOKENS["current"],
        )
    )
    fig_cap.add_trace(
        go.Bar(
            name=f"Proposed units ({sel['move']})",
            x=cap_df["factory_name"],
            y=cap_df["proposed_units"],
            marker_color=TOKENS["proposed"],
        )
    )
    if cap_mult is not None:
        fig_cap.add_trace(
            go.Scatter(
                name=f"Capacity cap ({float(cap_mult):.1f}x)",
                x=cap_df["factory_name"],
                y=cap_df["cap_units"],
                mode="lines+markers",
                line=dict(color=TOKENS["alert"], dash="dash"),
            )
        )
    fig_cap.update_layout(
        barmode="group",
        yaxis_title="Units",
        height=350,
        margin=dict(l=10, r=10, t=20, b=10),
    )
    st.plotly_chart(fig_cap, width="stretch")
    st.dataframe(
        cap_df.rename(
            columns={
                "factory_id": "Factory ID",
                "factory_name": "Factory",
                "current_units": "Current units",
                "proposed_units": "Proposed units",
                "cap_units": "Capacity cap (units)",
            }
        ),
        width="stretch",
        hide_index=True,
    )
