"""Shared visual tokens and formatting utilities per docs/design.md."""

from __future__ import annotations

import math

TOKENS = {
    "ink": "#2E1F1B",
    "paper": "#FFFFFF",
    "shelf": "#F3F4F6",
    "current": "#7A7F87",
    "proposed": "#5B2A86",
    "gain": "#0F766E",
    "caution": "#B45309",
    "alert": "#B42318",
}


def fmt_miles(val: float | None) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "N/A"
    return f"{val:,.0f} mi"


def fmt_days(val: float | None) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "N/A"
    return f"{val:.1f} days"


def fmt_pct_change(val: float | None) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "N/A"
    return f"{val:+.1f}%"


def fmt_usd_delta(val: float | None) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "N/A"
    if val >= 0:
        return f"+${val:,.2f}"
    return f"-${abs(val):,.2f}"


def fmt_usd(val: float | None) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return "N/A"
    return f"${val:,.2f}"


def risk_badge(level: str) -> str:
    if level == "High":
        return "✕ High"
    if level == "Medium":
        return "⚠ Medium"
    return "✓ Low"
