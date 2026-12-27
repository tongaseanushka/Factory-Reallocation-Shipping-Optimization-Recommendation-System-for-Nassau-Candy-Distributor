"""Persistent sidebar filters, priority slider, and editable assumption controls."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import pandas as pd
import streamlit as st

from app.components.data_loader import (
    get_default_assumptions,
    get_factories,
    get_orders,
    get_products,
)


def _init_session_defaults() -> None:
    defaults = get_default_assumptions()
    if "assumptions" not in st.session_state:
        st.session_state["assumptions"] = deepcopy(defaults)

    orders = get_orders()
    products = get_products()

    if "selected_product_id" not in st.session_state:
        st.session_state["selected_product_id"] = str(products["product_id"].iloc[0])
    if "selected_regions" not in st.session_state:
        st.session_state["selected_regions"] = sorted(orders["region"].unique().tolist())
    if "selected_ship_modes" not in st.session_state:
        st.session_state["selected_ship_modes"] = sorted(orders["ship_mode"].unique().tolist())
    if "priority_weight" not in st.session_state:
        st.session_state["priority_weight"] = 0.5
    if "proposed_factory_id" not in st.session_state:
        st.session_state["proposed_factory_id"] = None


def reset_assumptions_to_defaults() -> None:
    defaults = get_default_assumptions()
    st.session_state["assumptions"] = deepcopy(defaults)
    st.session_state["inp_miles_per_day"] = float(defaults["miles_per_day"])
    st.session_state["inp_freight_rate"] = float(defaults["freight_rate_usd_per_unit_mile"])
    for fid, val in defaults["factory_cost_index"].items():
        st.session_state[f"inp_cost_{fid}"] = float(val)
    st.session_state["inp_cap_unlimited"] = False
    st.session_state["inp_cap_mult"] = float(defaults["capacity_cap_multiple"])
    st.session_state["inp_switch_cost"] = float(defaults["switching_cost_usd"])
    st.session_state["inp_min_support"] = int(defaults["min_support_lines"])
    st.session_state["inp_cap_verified"] = bool(defaults.get("capability_verified", False))
    st.session_state["inp_a2_validated"] = bool(
        defaults.get("transit_assumption_validated", False)
    )
    for fid, divs in defaults["compatibility"].items():
        for div, allowed in divs.items():
            st.session_state[f"inp_compat_{fid}_{div}"] = bool(allowed)


def render_sidebar(allow_all_products: bool = False) -> tuple[dict[str, Any], float, dict[str, Any]]:
    """Render shared sidebar controls and return (filters, priority_weight, assumptions)."""
    _init_session_defaults()
    orders = get_orders()
    products = get_products()
    factories = get_factories()
    defaults = get_default_assumptions()

    all_regions = sorted(orders["region"].unique().tolist())
    all_modes = sorted(orders["ship_mode"].unique().tolist())

    with st.sidebar:
        st.markdown("### Controls")

        prod_options = products["product_id"].tolist()
        prod_labels = {
            row.product_id: f"{row.name} ({row.current_factory_id})"
            for row in products.itertuples(index=False)
        }

        if allow_all_products:
            choices = ["ALL"] + prod_options
            prod_labels["ALL"] = "All products"
            current_sel = st.session_state.get("selected_product_id_multi", "ALL")
            if current_sel not in choices:
                current_sel = "ALL"
            selected_prod = st.selectbox(
                "Product",
                options=choices,
                index=choices.index(current_sel),
                format_func=lambda x: prod_labels.get(x, x),
                key="selected_product_id_multi",
            )
        else:
            current_sel = st.session_state.get("selected_product_id", prod_options[0])
            if current_sel not in prod_options:
                current_sel = prod_options[0]
            selected_prod = st.selectbox(
                "Product",
                options=prod_options,
                index=prod_options.index(current_sel),
                format_func=lambda x: prod_labels.get(x, x),
                key="selected_product_id",
            )

        selected_regions = st.multiselect(
            "Region",
            options=all_regions,
            default=st.session_state.get("selected_regions", all_regions),
            key="selected_regions",
        )
        selected_modes = st.multiselect(
            "Ship mode",
            options=all_modes,
            default=st.session_state.get("selected_ship_modes", all_modes),
            key="selected_ship_modes",
        )

        st.markdown("---")
        weight = st.slider(
            "Priority (0 = Profit, 1 = Speed)",
            min_value=0.0,
            max_value=1.0,
            value=float(st.session_state.get("priority_weight", 0.5)),
            step=0.05,
            key="priority_weight",
        )

        cur_cfg = st.session_state["assumptions"]
        cost_vals = list(cur_cfg["factory_cost_index"].values())
        if len(set(round(float(x), 4) for x in cost_vals)) <= 1:
            st.caption("Speed and profit agree under these assumptions, so this has little effect.")

        with st.expander("Assumptions", expanded=False):
            st.button(
                "Reset to defaults",
                on_click=reset_assumptions_to_defaults,
                width="stretch",
            )

            miles_per_day = st.slider(
                "Transit speed (mi/day, Est.)",
                min_value=300.0,
                max_value=800.0,
                value=float(cur_cfg["miles_per_day"]),
                step=25.0,
                key="inp_miles_per_day",
            )
            freight_rate = st.number_input(
                "Freight rate ($/unit-mile)",
                min_value=0.0,
                max_value=0.0005,
                value=float(cur_cfg["freight_rate_usd_per_unit_mile"]),
                step=0.00005,
                format="%.5f",
                key="inp_freight_rate",
            )

            st.markdown("**Factory cost index (1.00 = baseline)**")
            cost_indices: dict[str, float] = {}
            for fac in factories.itertuples(index=False):
                fid = str(fac.factory_id)
                cost_indices[fid] = st.slider(
                    f"{fac.name} ({fid})",
                    min_value=0.80,
                    max_value=1.20,
                    value=float(cur_cfg["factory_cost_index"].get(fid, 1.0)),
                    step=0.02,
                    key=f"inp_cost_{fid}",
                )

            cap_unlimited = st.checkbox(
                "Unlimited factory capacity",
                value=cur_cfg.get("capacity_cap_multiple") is None,
                key="inp_cap_unlimited",
            )
            if cap_unlimited:
                cap_mult: float | None = None
            else:
                default_cap = cur_cfg.get("capacity_cap_multiple") or defaults["capacity_cap_multiple"]
                cap_mult = st.slider(
                    "Capacity cap multiple (of current units)",
                    min_value=1.0,
                    max_value=3.0,
                    value=float(default_cap),
                    step=0.1,
                    key="inp_cap_mult",
                )

            switching_cost = st.number_input(
                "One-time switching cost (USD, shown separately)",
                min_value=0.0,
                value=float(cur_cfg.get("switching_cost_usd", 0.0)),
                step=500.0,
                key="inp_switch_cost",
            )
            min_support = st.number_input(
                "Min support lines",
                min_value=1,
                max_value=200,
                value=int(cur_cfg.get("min_support_lines", 30)),
                step=5,
                key="inp_min_support",
            )

            st.markdown("**Division compatibility matrix**")
            compat: dict[str, dict[str, bool]] = {}
            divisions = ["Chocolate", "Sugar", "Other"]
            for fac in factories.itertuples(index=False):
                fid = str(fac.factory_id)
                compat[fid] = {}
                cols = st.columns(3)
                for i, div in enumerate(divisions):
                    cur_val = bool(cur_cfg.get("compatibility", {}).get(fid, {}).get(div, False))
                    compat[fid][div] = cols[i].checkbox(
                        f"{fid}:{div[:4]}",
                        value=cur_val,
                        key=f"inp_compat_{fid}_{div}",
                        help=f"Allow {fac.name} ({fid}) to produce {div}",
                    )

            st.markdown("**Business confirmation status**")
            cap_verified = st.checkbox(
                "Plant capability verified",
                value=bool(cur_cfg.get("capability_verified", False)),
                key="inp_cap_verified",
            )
            a2_validated = st.checkbox(
                "Transit-speed assumption validated",
                value=bool(cur_cfg.get("transit_assumption_validated", False)),
                key="inp_a2_validated",
            )

            updated = deepcopy(cur_cfg)
            updated["miles_per_day"] = float(miles_per_day)
            updated["freight_rate_usd_per_unit_mile"] = float(freight_rate)
            updated["factory_cost_index"] = cost_indices
            updated["capacity_cap_multiple"] = cap_mult
            updated["switching_cost_usd"] = float(switching_cost)
            updated["min_support_lines"] = int(min_support)
            updated["compatibility"] = compat
            updated["capability_verified"] = bool(cap_verified)
            updated["transit_assumption_validated"] = bool(a2_validated)
            st.session_state["assumptions"] = updated

    filters = {
        "product_id": selected_prod,
        "regions": selected_regions,
        "ship_modes": selected_modes,
    }
    return filters, float(weight), st.session_state["assumptions"]
