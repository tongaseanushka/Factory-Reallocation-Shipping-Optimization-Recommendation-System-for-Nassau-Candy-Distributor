"""KPI summary cards distinguishing measured metrics from estimates."""

from __future__ import annotations

import streamlit as st


def render_kpi_cards(items: list[dict[str, str]]) -> None:
    """Render a row of KPI metrics using Streamlit columns."""
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            st.metric(
                label=item["label"],
                value=item["value"],
                delta=item.get("delta"),
                delta_color=item.get("delta_color", "normal"),
                help=item.get("help"),
            )
