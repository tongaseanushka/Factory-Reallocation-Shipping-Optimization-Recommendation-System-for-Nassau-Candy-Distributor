"""Interactive Plotly route map with solid current lines and dashed proposed lines."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from app.components.theme import TOKENS


def build_route_map(
    orders_sub: pd.DataFrame,
    factories: pd.DataFrame,
    current_factory_id: str,
    proposed_factory_id: str | None = None,
) -> tuple[go.Figure, pd.DataFrame]:
    """Build North America route map and an accessible state-level summary table."""
    line_spec = ("order_lines", "sum") if "order_lines" in orders_sub.columns else ("row_id", "count")
    state_agg = orders_sub.groupby(
        ["state_province", "country", "region", "dest_lat", "dest_lon"],
        as_index=False,
    ).agg(
        units=("units", "sum"),
        order_lines=line_spec,
        current_distance_mi=("distance_mi", "mean"),
    )

    fac_map = factories.set_index("factory_id")
    cur_fac = fac_map.loc[current_factory_id]

    fig = go.Figure()
    max_units = max(float(state_agg["units"].max()), 1.0)

    # Current factory routes (solid grey lines)
    for row in state_agg.itertuples(index=False):
        width = 1.0 + 4.0 * (float(row.units) / max_units)
        fig.add_trace(
            go.Scattergeo(
                lon=[float(cur_fac["lon"]), float(row.dest_lon)],
                lat=[float(cur_fac["lat"]), float(row.dest_lat)],
                mode="lines",
                line=dict(width=width, color=TOKENS["current"], dash="solid"),
                opacity=0.45,
                hoverinfo="text",
                text=(
                    f"Current: {cur_fac['name']} -> {row.state_province} "
                    f"({int(row.units):,} units, {row.current_distance_mi:,.0f} mi)"
                ),
                showlegend=False,
            )
        )

    # Proposed factory routes (dashed purple lines, Est.)
    if proposed_factory_id and proposed_factory_id != current_factory_id:
        prop_fac = fac_map.loc[proposed_factory_id]
        for row in state_agg.itertuples(index=False):
            width = 1.0 + 4.0 * (float(row.units) / max_units)
            fig.add_trace(
                go.Scattergeo(
                    lon=[float(prop_fac["lon"]), float(row.dest_lon)],
                    lat=[float(prop_fac["lat"]), float(row.dest_lat)],
                    mode="lines",
                    line=dict(width=width, color=TOKENS["proposed"], dash="dash"),
                    opacity=0.70,
                    hoverinfo="text",
                    text=(
                        f"Proposed: {prop_fac['name']} -> {row.state_province} "
                        f"({int(row.units):,} units)"
                    ),
                    showlegend=False,
                )
            )

    # Customer state/province markers
    fig.add_trace(
        go.Scattergeo(
            lon=state_agg["dest_lon"],
            lat=state_agg["dest_lat"],
            mode="markers",
            name="Customer states/provinces",
            marker=dict(
                size=6 + 14 * (state_agg["units"] / max_units),
                color="#374151",
                opacity=0.75,
                line=dict(width=0.5, color="#FFFFFF"),
            ),
            text=[
                f"{r.state_province} ({r.region}): {int(r.units):,} units, {int(r.order_lines)} lines"
                for r in state_agg.itertuples(index=False)
            ],
            hoverinfo="text",
        )
    )

    # Factory markers
    for fac in factories.itertuples(index=False):
        fid = str(fac.factory_id)
        if fid == proposed_factory_id and fid != current_factory_id:
            color = TOKENS["proposed"]
            symbol = "diamond"
            label = f"{fac.name} ({fid}) [Proposed]"
            size = 15
        elif fid == current_factory_id:
            color = TOKENS["current"]
            symbol = "square"
            label = f"{fac.name} ({fid}) [Current]"
            size = 14
        else:
            color = "#9CA3AF"
            symbol = "circle"
            label = f"{fac.name} ({fid})"
            size = 10

        fig.add_trace(
            go.Scattergeo(
                lon=[float(fac.lon)],
                lat=[float(fac.lat)],
                mode="markers+text",
                name=label,
                text=[fid],
                textposition="top center",
                marker=dict(
                    size=size,
                    color=color,
                    symbol=symbol,
                    line=dict(width=1.5, color="#FFFFFF"),
                ),
                hovertext=label,
                hoverinfo="text",
            )
        )

    fig.update_layout(
        geo=dict(
            scope="north america",
            projection_type="azimuthal equal area",
            showland=True,
            landcolor="#F9FAFB",
            subunitcolor="#E5E7EB",
            countrycolor="#D1D5DB",
            showsubunits=True,
            showcountries=True,
            lataxis=dict(range=[24, 58]),
            lonaxis=dict(range=[-132, -55]),
        ),
        margin=dict(l=0, r=0, t=20, b=0),
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=-0.12),
    )

    table_df = state_agg.sort_values("units", ascending=False).loc[
        :, ["state_province", "country", "region", "order_lines", "units", "current_distance_mi"]
    ].rename(
        columns={
            "state_province": "State/Province",
            "country": "Country",
            "region": "Region",
            "order_lines": "Order lines",
            "units": "Units",
            "current_distance_mi": "Current distance (mi)",
        }
    )
    table_df["Current distance (mi)"] = table_df["Current distance (mi)"].round(0)
    return fig, table_df.reset_index(drop=True)
