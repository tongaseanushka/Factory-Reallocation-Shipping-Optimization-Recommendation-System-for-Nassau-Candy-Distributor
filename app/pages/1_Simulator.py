"""Page 1: Factory Optimization Simulator (FR-03)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import streamlit as st

st.set_page_config(page_title="Factory Optimization Simulator", page_icon="🏭", layout="wide")

from app.components.assumption_strip import render_assumption_strip
from app.components.data_loader import ensure_model_or_stop, get_factories, get_orders
from app.components.filters import render_sidebar
from app.components.kpi_cards import render_kpi_cards
from app.components.route_map import build_route_map
from app.components.theme import (
    fmt_days,
    fmt_miles,
    fmt_pct_change,
    fmt_usd_delta,
    risk_badge,
)
from nassau.engine.scenario import simulate
from nassau.engine.transit import filter_orders

st.title("Factory Optimization Simulator")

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
alts = sim_df.loc[sim_df["feasible"] & (~sim_df["is_current"])].copy()
beneficial = alts.loc[
    (alts["distance_mi"] < current_row["distance_mi"]) | (alts["profit_change_usd"] > 0)
].sort_values(by=["distance_mi", "profit_change_usd"], ascending=[True, False])

if beneficial.empty:
    best_row = current_row
    headline = f"No feasible move beats the current assignment ({current_row['factory_name']}) for {product_name} under these settings."
else:
    best_row = beneficial.iloc[0]
    cap_note = (
        "Capability verified."
        if assumptions.get("capability_verified", False)
        else "Capability not verified."
    )
    headline = f"{best_row['factory_name']} is closest among feasible options for {product_name}. {cap_note}"

st.subheader(headline)

lines_count = int(current_row["order_lines"])
if lines_count < int(assumptions.get("min_support_lines", 30)):
    st.warning(f"Only {lines_count} order lines. Treat as indicative.")

only_same_day = bool((filtered["ship_mode"] == "Same Day").all())
if only_same_day:
    st.info("Same Day orders already leave within a day, so time change isn't shown.")

render_kpi_cards(
    [
        {
            "label": f"Current distance ({current_row['factory_id']})",
            "value": fmt_miles(float(current_row["distance_mi"])),
        },
        {
            "label": f"Proposed distance ({best_row['factory_id']})",
            "value": fmt_miles(float(best_row["distance_mi"])),
            "delta": None
            if best_row["is_current"]
            else fmt_pct_change(float(best_row["distance_change_pct"])),
            "delta_color": "inverse",
        },
        {
            "label": f"Est. days to ship ({best_row['factory_id']})",
            "value": fmt_days(float(best_row["est_days"])),
            "delta": None
            if (best_row["is_current"] or only_same_day)
            else fmt_pct_change(float(best_row["days_change_pct"])),
            "delta_color": "inverse",
        },
        {
            "label": f"Est. profit change ({best_row['factory_id']})",
            "value": fmt_usd_delta(float(best_row["profit_change_usd"])),
        },
    ]
)

fac_choices = sim_df["factory_id"].tolist()
fac_labels = {
    row.factory_id: f"{row.factory_name} ({row.factory_id})"
    + (" [Current]" if row.is_current else (" [Infeasible]" if not row.feasible else ""))
    for row in sim_df.itertuples(index=False)
}
default_idx = fac_choices.index(str(best_row["factory_id"]))
map_factory = st.selectbox(
    "Compare factory on map (solid grey = current, dashed purple = Est. proposed)",
    options=fac_choices,
    index=default_idx,
    format_func=lambda f: fac_labels.get(f, f),
)

fig, state_table = build_route_map(
    orders_sub=filtered,
    factories=factories,
    current_factory_id=str(current_row["factory_id"]),
    proposed_factory_id=map_factory,
)
st.plotly_chart(fig, width="stretch")

with st.expander("State/province route table (accessible equivalent)", expanded=False):
    st.dataframe(state_table, width="stretch", hide_index=True)

st.subheader("All five factories")
table_df = sim_df.loc[
    :,
    [
        "factory_name",
        "feasible",
        "reason",
        "distance_mi",
        "distance_change_pct",
        "est_days",
        "days_change_pct",
        "profit_change_usd",
        "confidence",
        "confidence_label",
        "risk_level",
        "risk_flags_str",
    ],
].copy()

table_df["feasible"] = table_df["feasible"].map(lambda x: "✓ Yes" if x else "✕ No")
table_df["distance_mi"] = table_df["distance_mi"].map(fmt_miles)
table_df["distance_change_pct"] = table_df["distance_change_pct"].map(fmt_pct_change)
table_df["est_days"] = table_df["est_days"].map(fmt_days)
table_df["days_change_pct"] = table_df["days_change_pct"].map(fmt_pct_change)
table_df["profit_change_usd"] = table_df["profit_change_usd"].map(fmt_usd_delta)
table_df["Confidence"] = [
    f"{c:.2f} ({lbl})" for c, lbl in zip(table_df["confidence"], table_df["confidence_label"])
]
table_df["Risk"] = table_df["risk_level"].map(risk_badge)

display_cols = table_df.loc[
    :,
    [
        "factory_name",
        "feasible",
        "reason",
        "distance_mi",
        "distance_change_pct",
        "est_days",
        "days_change_pct",
        "profit_change_usd",
        "Confidence",
        "Risk",
        "risk_flags_str",
    ],
]
display_cols.columns = [
    "Factory",
    "Feasible",
    "Status / Reason",
    "Distance (measured)",
    "Distance Δ",
    "Est. days to ship",
    "Est. time Δ",
    "Est. profit change",
    "Confidence",
    "Risk",
    "Flags",
]
st.dataframe(display_cols, width="stretch", hide_index=True)
