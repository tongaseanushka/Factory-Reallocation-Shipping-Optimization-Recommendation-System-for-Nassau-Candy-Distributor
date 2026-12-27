"""Route clustering (factory x state x ship mode) using K-means and silhouette selection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from nassau.config import CLUSTERS_PATH, RANDOM_STATE
from nassau.data.load import load_processed_orders
from nassau.models.predict import get_ship_mode_baselines, load_model_artifact

CLUSTER_FEATURE_COLUMNS: tuple[str, ...] = (
    "distance_mi",
    "order_lines",
    "units",
    "residual_delay_days",
    "gross_margin_pct",
)


def build_route_features(
    orders: pd.DataFrame,
    model_artifact: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Aggregate orders into factory x state x ship_mode routes with clustering features."""
    art = model_artifact if model_artifact is not None else load_model_artifact()
    baselines = get_ship_mode_baselines(art)

    if "order_lines" in orders.columns and "lead_days_sum" in orders.columns:
        grouped = orders.groupby(
            [
                "current_factory_id",
                "current_factory_name",
                "country",
                "state_province",
                "region",
                "ship_mode",
            ],
            as_index=False,
        ).agg(
            distance_mi=("distance_mi", "mean"),
            order_lines=("order_lines", "sum"),
            units=("units", "sum"),
            lead_days_sum=("lead_days_sum", "sum"),
            sales=("sales", "sum"),
            gross_profit=("gross_profit", "sum"),
        )
        grouped["mean_lead_days"] = grouped["lead_days_sum"] / grouped["order_lines"]
        grouped = grouped.loc[
            :,
            [
                "current_factory_id",
                "current_factory_name",
                "country",
                "state_province",
                "region",
                "ship_mode",
                "distance_mi",
                "order_lines",
                "units",
                "mean_lead_days",
                "sales",
                "gross_profit",
            ],
        ]
    else:
        grouped = orders.groupby(
            [
                "current_factory_id",
                "current_factory_name",
                "country",
                "state_province",
                "region",
                "ship_mode",
            ],
            as_index=False,
        ).agg(
            distance_mi=("distance_mi", "mean"),
            order_lines=("row_id", "count"),
            units=("units", "sum"),
            mean_lead_days=("lead_days", "mean"),
            sales=("sales", "sum"),
            gross_profit=("gross_profit", "sum"),
        )

    grouped["ship_mode_baseline_days"] = grouped["ship_mode"].map(baselines).astype(float)
    grouped["residual_delay_days"] = (
        grouped["mean_lead_days"] - grouped["ship_mode_baseline_days"]
    )
    grouped["gross_margin_pct"] = np.where(
        grouped["sales"] > 0.0,
        grouped["gross_profit"] / grouped["sales"] * 100.0,
        0.0,
    )
    grouped["unit_miles"] = grouped["units"] * grouped["distance_mi"]
    grouped["route_label"] = (
        grouped["current_factory_id"]
        + " -> "
        + grouped["state_province"]
        + " ("
        + grouped["ship_mode"]
        + ")"
    )
    return grouped


def _name_clusters_from_profiles(routes: pd.DataFrame) -> tuple[dict[int, str], dict[int, str]]:
    """Assign deterministic plain-language names and one-sentence summaries per cluster."""
    summary = routes.groupby("cluster_id", as_index=False).agg(
        mean_dist=("distance_mi", "mean"),
        mean_units=("units", "mean"),
        mean_margin=("gross_margin_pct", "mean"),
        mean_resid=("residual_delay_days", "mean"),
        n_routes=("route_label", "count"),
    )

    overall_dist_med = float(routes["distance_mi"].median())
    overall_units_p75 = float(routes["units"].quantile(0.75))
    overall_margin_p25 = float(routes["gross_margin_pct"].quantile(0.25))

    names: dict[int, str] = {}
    descriptions: dict[int, str] = {}
    used_names: dict[str, int] = {}

    for row in summary.itertuples(index=False):
        cid = int(row.cluster_id)
        dist = float(row.mean_dist)
        units = float(row.mean_units)
        margin = float(row.mean_margin)
        resid = float(row.mean_resid)

        if units >= overall_units_p75 and dist >= overall_dist_med:
            base_name = "High-volume long-haul routes"
            desc = (
                f"High shipping volume ({units:.0f} avg units) moving across long distances "
                f"({dist:.0f} avg mi); priority candidates for haul reduction."
            )
        elif units >= overall_units_p75:
            base_name = "High-volume core routes"
            desc = (
                f"Concentrated order volume ({units:.0f} avg units) over moderate distances "
                f"({dist:.0f} avg mi) with {margin:.1f}% avg margin."
            )
        elif margin <= overall_margin_p25:
            base_name = "Lower-margin specialty routes"
            desc = (
                f"Lower gross margin routes ({margin:.1f}% avg margin, {units:.0f} avg units) "
                f"where cost index or freight changes matter most."
            )
        elif dist >= overall_dist_med:
            base_name = "Long-haul lower-volume routes"
            desc = (
                f"Long-distance lanes ({dist:.0f} avg mi) carrying lighter volume ({units:.0f} avg units) "
                f"with dispatch timing near ship-mode baseline ({resid:+.2f} days)."
            )
        else:
            base_name = "Short-haul lower-volume routes"
            desc = (
                f"Shorter regional lanes ({dist:.0f} avg mi, {units:.0f} avg units) "
                f"with {margin:.1f}% avg gross margin."
            )

        count = used_names.get(base_name, 0) + 1
        used_names[base_name] = count
        final_name = base_name if count == 1 else f"{base_name} ({count})"
        names[cid] = final_name
        descriptions[cid] = desc

    return names, descriptions


def cluster_routes(
    orders: pd.DataFrame | None = None,
    model_artifact: dict[str, Any] | None = None,
    k_range: range = range(2, 7),
    save_path: Path | str | None = CLUSTERS_PATH,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Standardize route features, pick K via silhouette score, and return clustered routes."""
    df_orders = orders if orders is not None else load_processed_orders()
    routes = build_route_features(df_orders, model_artifact=model_artifact)

    X = routes.loc[:, list(CLUSTER_FEATURE_COLUMNS)].to_numpy(dtype=float)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    silhouette_by_k: dict[int, float] = {}
    models_by_k: dict[int, KMeans] = {}
    max_k = min(max(k_range), len(routes) - 1)
    valid_ks = [k for k in k_range if 2 <= k <= max_k]

    for k in valid_ks:
        km = KMeans(n_clusters=k, n_init=20, random_state=RANDOM_STATE)
        labels = km.fit_predict(X_scaled)
        silhouette_by_k[k] = round(float(silhouette_score(X_scaled, labels)), 4)
        models_by_k[k] = km

    best_k = max(valid_ks, key=lambda k: (silhouette_by_k[k], -k))
    best_model = models_by_k[best_k]
    routes["cluster_id"] = best_model.predict(X_scaled).astype(int)

    # Check stability across alternate seeds via Adjusted Rand Index
    seed_aris: list[float] = []
    ref_labels = routes["cluster_id"].to_numpy()
    for alt_seed in (0, 1, 7, 99):
        alt_km = KMeans(n_clusters=best_k, n_init=20, random_state=alt_seed)
        alt_labels = alt_km.fit_predict(X_scaled)
        seed_aris.append(float(adjusted_rand_score(ref_labels, alt_labels)))

    names, descriptions = _name_clusters_from_profiles(routes)
    routes["cluster_name"] = routes["cluster_id"].map(names)
    routes["cluster_description"] = routes["cluster_id"].map(descriptions)

    if save_path is not None:
        target = Path(save_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        routes.to_parquet(target, index=False)

    meta = {
        "best_k": int(best_k),
        "silhouette_by_k": silhouette_by_k,
        "best_silhouette": silhouette_by_k[best_k],
        "mean_seed_ari": round(float(np.mean(seed_aris)), 4),
        "min_seed_ari": round(float(np.min(seed_aris)), 4),
        "n_routes": int(len(routes)),
        "cluster_names": names,
        "cluster_descriptions": descriptions,
    }
    return routes, meta


def get_slow_routes(
    routes: pd.DataFrame,
    min_lines: int = 10,
    top_n: int = 15,
) -> pd.DataFrame:
    """Return routes with highest positive order-to-ship delay variation above ship-mode mean."""
    sub = routes.loc[routes["order_lines"] >= min_lines].copy()
    return sub.sort_values(
        by=["residual_delay_days", "order_lines"],
        ascending=[False, False],
    ).head(top_n).reset_index(drop=True)


def get_high_volume_long_haul_routes(
    routes: pd.DataFrame,
    top_n: int = 15,
) -> pd.DataFrame:
    """Return highest unit-mile routes (high volume on long routes)."""
    return routes.sort_values(
        by=["unit_miles", "distance_mi"],
        ascending=[False, False],
    ).head(top_n).reset_index(drop=True)


def get_high_volume_long_haul_region_products(
    orders: pd.DataFrame,
    top_n: int = 15,
) -> pd.DataFrame:
    """Return high-volume long-haul region x product pairs (PRD FR-10)."""
    line_spec = ("order_lines", "sum") if "order_lines" in orders.columns else ("row_id", "count")
    grp = orders.groupby(
        ["region", "product_id", "product_name", "current_factory_id", "current_factory_name"],
        as_index=False,
    ).agg(
        order_lines=line_spec,
        units=("units", "sum"),
        sales=("sales", "sum"),
        gross_profit=("gross_profit", "sum"),
        unit_miles=("distance_mi", lambda s: 0.0),
    )
    # Compute unit-weighted distance and unit_miles cleanly
    unit_miles = (
        orders.assign(_um=orders["units"] * orders["distance_mi"])
        .groupby(["region", "product_id"], as_index=False)["_um"]
        .sum()
        .rename(columns={"_um": "unit_miles"})
    )
    grp = grp.drop(columns=["unit_miles"]).merge(unit_miles, on=["region", "product_id"])
    grp["unit_weighted_dist_mi"] = (grp["unit_miles"] / grp["units"]).round(2)
    grp["gross_margin_pct"] = (grp["gross_profit"] / grp["sales"] * 100.0).round(2)
    return grp.sort_values("unit_miles", ascending=False).head(top_n).reset_index(drop=True)


if __name__ == "__main__":
    clustered, summary = cluster_routes()
    print(f"Clustered {summary['n_routes']} routes into k={summary['best_k']} (silhouette={summary['best_silhouette']}, mean ARI={summary['mean_seed_ari']})")
    for cid, cname in sorted(summary["cluster_names"].items()):
        print(f"  Cluster {cid}: {cname} — {summary['cluster_descriptions'][cid]}")
