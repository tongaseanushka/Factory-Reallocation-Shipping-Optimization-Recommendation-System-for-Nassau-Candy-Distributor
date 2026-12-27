"""Build processed orders parquet without customer PII fields."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from nassau.config import (
    FACTORIES_PATH,
    PROCESSED_ORDERS_PATH,
    PRODUCTS_PATH,
    PUBLIC_ORDERS_PATH,
    RAW_DATA_PATH,
    STATE_CENTROIDS_PATH,
)
from nassau.data.clean import clean_orders
from nassau.data.load import (
    load_factories,
    load_orders,
    load_products,
    load_state_centroids,
)
from nassau.data.validate import validate_orders
from nassau.features.geo import add_distances

PROCESSED_COLUMNS: tuple[str, ...] = (
    "row_id",
    "order_id",
    "order_id_year",
    "order_date",
    "ship_date",
    "corrected_order_date",
    "corrected_ship_date",
    "raw_lead_days",
    "lead_days",
    "lead_flag",
    "ship_mode",
    "country",
    "region",
    "state_province",
    "product_id",
    "product_name",
    "division",
    "current_factory_id",
    "current_factory_name",
    "factory_lat",
    "factory_lon",
    "dest_lat",
    "dest_lon",
    "distance_mi",
    "sales",
    "units",
    "cost",
    "gross_profit",
)


AGGREGATED_GROUP_COLUMNS: tuple[str, ...] = (
    "country",
    "region",
    "state_province",
    "ship_mode",
    "product_id",
    "product_name",
    "division",
    "current_factory_id",
    "current_factory_name",
    "factory_lat",
    "factory_lon",
    "dest_lat",
    "dest_lon",
    "distance_mi",
)


def build_aggregated_orders(
    processed_df: pd.DataFrame,
    output_path: Path | str | None = PUBLIC_ORDERS_PATH,
) -> pd.DataFrame:
    """Aggregate processed orders without row/order/customer keys for public deployment."""
    agg = processed_df.groupby(list(AGGREGATED_GROUP_COLUMNS), as_index=False).agg(
        order_lines=("row_id", "count"),
        units=("units", "sum"),
        sales=("sales", "sum"),
        cost=("cost", "sum"),
        gross_profit=("gross_profit", "sum"),
        lead_days_sum=("lead_days", "sum"),
        lead_flag_count=("lead_flag", "sum"),
    )
    if output_path is not None:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        agg.to_parquet(target, index=False)
    return agg


def build_processed_orders(
    raw_path: Path | str | None = None,
    output_path: Path | str | None = None,
    public_output_path: Path | str | None = PUBLIC_ORDERS_PATH,
    factories_path: Path | str | None = None,
    products_path: Path | str | None = None,
    centroids_path: Path | str | None = None,
) -> pd.DataFrame:
    """Run load -> validate -> clean -> add_distances and write orders.parquet and orders_agg.parquet."""
    raw_df = load_orders(raw_path or RAW_DATA_PATH)
    factories = load_factories(factories_path or FACTORIES_PATH)
    products = load_products(products_path or PRODUCTS_PATH)
    centroids = load_state_centroids(centroids_path or STATE_CENTROIDS_PATH)

    validate_orders(raw_df, products=products, centroids=centroids)
    cleaned = clean_orders(raw_df)
    featured = add_distances(cleaned, factories=factories, centroids=centroids, products=products)

    processed = featured.loc[:, list(PROCESSED_COLUMNS)].copy()
    target = Path(output_path) if output_path is not None else PROCESSED_ORDERS_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    processed.to_parquet(target, index=False)

    if public_output_path is not None:
        build_aggregated_orders(processed, output_path=public_output_path)

    return processed


if __name__ == "__main__":
    df_out = build_processed_orders()
    print(f"Wrote {len(df_out)} processed rows to {PROCESSED_ORDERS_PATH} and aggregated file to {PUBLIC_ORDERS_PATH}")
