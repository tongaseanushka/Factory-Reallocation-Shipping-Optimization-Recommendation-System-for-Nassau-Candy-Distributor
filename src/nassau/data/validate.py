"""Schema, arithmetic, date, and referential integrity validation."""

from __future__ import annotations

import pandas as pd

from nassau.data.load import load_products, load_state_centroids

EXPECTED_COLUMNS: tuple[str, ...] = (
    "Row ID",
    "Order ID",
    "Order Date",
    "Ship Date",
    "Ship Mode",
    "Customer ID",
    "Country/Region",
    "City",
    "State/Province",
    "Postal Code",
    "Division",
    "Region",
    "Product ID",
    "Product Name",
    "Sales",
    "Units",
    "Gross Profit",
    "Cost",
)

PROFIT_TOLERANCE = 0.01


def validate_orders(
    df: pd.DataFrame,
    products: pd.DataFrame | None = None,
    centroids: pd.DataFrame | None = None,
) -> None:
    """Validate raw orders against schema, dates, financials, and reference keys.

    Raises ValueError on any failed check without mutating the input DataFrame.
    """
    if tuple(df.columns) != EXPECTED_COLUMNS:
        raise ValueError(
            f"Expected 18 columns {EXPECTED_COLUMNS}, got {tuple(df.columns)}."
        )
    if df.empty:
        raise ValueError("Orders DataFrame is empty.")

    null_counts = df.isna().sum()
    if int(null_counts.sum()) > 0:
        bad_cols = null_counts[null_counts > 0].to_dict()
        raise ValueError(f"Unexpected missing values in columns: {bad_cols}.")

    if df["Row ID"].duplicated().any():
        raise ValueError("Duplicate Row ID values found.")

    order_parts = df["Order ID"].astype(str).str.split("-")
    if (order_parts.str.len() < 2).any():
        raise ValueError("Malformed Order ID missing year segment.")
    try:
        order_parts.str[1].astype(int)
    except ValueError as exc:
        raise ValueError("Order ID second segment is not an integer year.") from exc

    try:
        pd.to_datetime(df["Order Date"], format="%d-%m-%Y", errors="raise")
        pd.to_datetime(df["Ship Date"], format="%d-%m-%Y", errors="raise")
    except ValueError as exc:
        raise ValueError("Order Date or Ship Date failed %d-%m-%Y parsing.") from exc

    if (df["Units"] <= 0).any():
        raise ValueError("All order lines must have positive Units.")

    profit_diff = (df["Sales"] - df["Cost"] - df["Gross Profit"]).abs()
    if (profit_diff > PROFIT_TOLERANCE).any():
        max_diff = float(profit_diff.max())
        raise ValueError(
            f"Sales - Cost != Gross Profit (max diff {max_diff:.4f} > {PROFIT_TOLERANCE})."
        )

    products_ref = products if products is not None else load_products()
    missing_products = set(df["Product ID"].unique()) - set(
        products_ref["product_id"].unique()
    )
    if missing_products:
        raise ValueError(f"Unknown Product IDs: {sorted(missing_products)}.")

    div_check = df[["Product ID", "Division"]].drop_duplicates().merge(
        products_ref[["product_id", "division"]],
        left_on="Product ID",
        right_on="product_id",
        how="left",
    )
    mismatched_div = div_check[div_check["Division"] != div_check["division"]]
    if not mismatched_div.empty:
        raise ValueError(
            f"Division mismatch against products reference for Product IDs: "
            f"{mismatched_div['Product ID'].tolist()}."
        )

    centroids_ref = centroids if centroids is not None else load_state_centroids()
    raw_states = set(
        df[["State/Province", "Country/Region"]].drop_duplicates().itertuples(index=False, name=None)
    )
    ref_states = set(
        centroids_ref[["state_province", "country"]].drop_duplicates().itertuples(index=False, name=None)
    )
    missing_states = raw_states - ref_states
    if missing_states:
        raise ValueError(f"Unmatched State/Province entries: {sorted(missing_states)}.")
