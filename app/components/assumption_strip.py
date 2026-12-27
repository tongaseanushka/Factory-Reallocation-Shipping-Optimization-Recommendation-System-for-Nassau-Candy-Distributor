"""Assumption strip rendered under every screen title per docs/design.md."""

from __future__ import annotations

from typing import Any

import streamlit as st


def format_assumption_summary(assumptions: dict[str, Any]) -> str:
    speed = float(assumptions["miles_per_day"])
    rate = float(assumptions["freight_rate_usd_per_unit_mile"])
    cap = assumptions.get("capacity_cap_multiple")
    cap_txt = "unlimited" if cap is None else f"{float(cap):.1f}x"
    cost_vals = list(assumptions["factory_cost_index"].values())
    if len(set(round(float(x), 4) for x in cost_vals)) <= 1:
        cost_txt = f"cost index {float(cost_vals[0]):.2f} each"
    else:
        cost_txt = "custom cost indices"
    cap_status = "verified" if assumptions.get("capability_verified", False) else "unverified"
    switch_cost = float(assumptions.get("switching_cost_usd", 0.0))
    return (
        f"Assumed: {speed:.0f} mi/day · ${rate:.4f}/unit-mile · {cost_txt} · "
        f"cap {cap_txt} · switching ${switch_cost:,.0f} · capability {cap_status} "
        f"[edit in sidebar Assumptions]"
    )


def render_assumption_strip(assumptions: dict[str, Any]) -> None:
    st.caption(format_assumption_summary(assumptions))
