"""Build and execute notebooks/eda.ipynb top-to-bottom and save paper figures."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path

from nassau.config import PROJECT_ROOT

CELLS: list[dict] = [
    {
        "cell_type": "markdown",
        "source": (
            "# Exploratory Data Analysis — Nassau Candy Distributor\n\n"
            "This notebook evaluates the processed dataset (`data/processed/orders.parquet`, "
            "which excludes customer PII fields `customer_id`, `city`, and `postal_code`) "
            "across four core areas:\n"
            "1. Volume, sales, and gross margin by product, region, ship mode, and factory\n"
            "2. Order-to-ship delay before and after A1 date correction\n"
            "3. Factory-to-customer great-circle distance by route\n"
            "4. Data limitations shaping modeling and optimization\n"
        ),
    },
    {
        "cell_type": "code",
        "source": (
            "from pathlib import Path\n"
            "import json\n"
            "import matplotlib\n"
            "matplotlib.use('Agg')\n"
            "import matplotlib.pyplot as plt\n"
            "import numpy as np\n"
            "import pandas as pd\n\n"
            "from nassau.config import PROCESSED_ORDERS_PATH, PROJECT_ROOT, REPORTS_DIR\n"
            "from nassau.data.load import load_factories, load_products\n"
            "from nassau.features.geo import haversine_miles\n\n"
            "FIG_DIR = REPORTS_DIR / 'figures'\n"
            "FIG_DIR.mkdir(parents=True, exist_ok=True)\n\n"
            "df = pd.read_parquet(PROCESSED_ORDERS_PATH)\n"
            "factories = load_factories()\n"
            "products = load_products()\n"
            "print(f'Loaded {len(df):,} rows, {df[\"order_id\"].nunique():,} orders, {df[\"product_id\"].nunique()} products')\n"
            "print(f'Total Sales: ${df[\"sales\"].sum():,.2f} | Gross Profit: ${df[\"gross_profit\"].sum():,.2f} | Units: {int(df[\"units\"].sum()):,}')\n"
        ),
    },
    {
        "cell_type": "markdown",
        "source": "## 1. Volume, Sales, and Margin by Product, Region, Ship Mode, and Factory\n",
    },
    {
        "cell_type": "code",
        "source": (
            "def summarize_group(frame: pd.DataFrame, col: str) -> pd.DataFrame:\n"
            "    g = frame.groupby(col, as_index=False).agg(\n"
            "        order_lines=('row_id', 'count'),\n"
            "        units=('units', 'sum'),\n"
            "        sales=('sales', 'sum'),\n"
            "        cost=('cost', 'sum'),\n"
            "        gross_profit=('gross_profit', 'sum'),\n"
            "    )\n"
            "    g['margin_pct'] = (g['gross_profit'] / g['sales'] * 100.0).round(2)\n"
            "    w_dist = frame.groupby(col).apply(\n"
            "        lambda s: (s['distance_mi'] * s['units']).sum() / s['units'].sum(),\n"
            "        include_groups=False,\n"
            "    ).rename('unit_weighted_dist_mi')\n"
            "    g = g.merge(w_dist, on=col)\n"
            "    return g.sort_values('units', ascending=False).reset_index(drop=True)\n\n"
            "by_product = summarize_group(df, 'product_name')\n"
            "by_region = summarize_group(df, 'region')\n"
            "by_ship_mode = summarize_group(df, 'ship_mode')\n"
            "by_factory = summarize_group(df, 'current_factory_name')\n\n"
            "print('--- By Product ---')\n"
            "print(by_product.to_string(index=False))\n"
            "print('\\n--- By Region ---')\n"
            "print(by_region.to_string(index=False))\n"
            "print('\\n--- By Ship Mode ---')\n"
            "print(by_ship_mode.to_string(index=False))\n"
            "print('\\n--- By Current Factory ---')\n"
            "print(by_factory.to_string(index=False))\n"
        ),
    },
    {
        "cell_type": "code",
        "source": (
            "fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))\n"
            "p_sorted = by_product.sort_values('units', ascending=True)\n"
            "colors = ['#5B2A86' if u > 1000 else '#7A7F87' for u in p_sorted['units']]\n"
            "axes[0].barh(p_sorted['product_name'], p_sorted['units'], color=colors)\n"
            "axes[0].set_title('Units Sold by Product (Chocolate Dominates 96.5% of Rows)')\n"
            "axes[0].set_xlabel('Units')\n\n"
            "f_sorted = by_factory.sort_values('gross_profit', ascending=True)\n"
            "axes[1].barh(f_sorted['current_factory_name'], f_sorted['gross_profit'], color='#0F766E')\n"
            "axes[1].set_title('Gross Profit (USD) by Current Factory')\n"
            "axes[1].set_xlabel('Gross Profit (USD)')\n"
            "plt.tight_layout()\n"
            "fig.savefig(FIG_DIR / 'eda_volume_margin_by_product.png', dpi=150)\n"
            "plt.close(fig)\n"
            "print('Saved eda_volume_margin_by_product.png')\n"
        ),
    },
    {
        "cell_type": "markdown",
        "source": "## 2. Order-to-Ship Delay Before and After Date Correction (A1)\n",
    },
    {
        "cell_type": "code",
        "source": (
            "delay_stats = df.groupby('ship_mode', as_index=False).agg(\n"
            "    rows=('row_id', 'count'),\n"
            "    raw_mean=('raw_lead_days', 'mean'),\n"
            "    raw_min=('raw_lead_days', 'min'),\n"
            "    raw_max=('raw_lead_days', 'max'),\n"
            "    corr_mean=('lead_days', 'mean'),\n"
            "    corr_std=('lead_days', 'std'),\n"
            "    corr_min=('lead_days', 'min'),\n"
            "    corr_max=('lead_days', 'max'),\n"
            "    flagged_rows=('lead_flag', 'sum'),\n"
            ").sort_values('corr_mean')\n"
            "print('--- Raw vs Corrected Order-to-Ship Delay ---')\n"
            "print(delay_stats.to_string(index=False))\n"
            "corr_dist_delay = df['distance_mi'].corr(df['lead_days'])\n"
            "print(f'\\nPearson correlation(distance_mi, corrected lead_days): {corr_dist_delay:.6f}')\n\n"
            "fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))\n"
            "axes[0].hist(df['raw_lead_days'], bins=30, color='#B42318', alpha=0.8)\n"
            "axes[0].set_title('Raw Ship Date - Order Date (904 to 1,642 days)')\n"
            "axes[0].set_xlabel('Raw Days')\n"
            "axes[0].set_ylabel('Order Lines')\n\n"
            "order_modes = ['Same Day', 'First Class', 'Second Class', 'Standard Class']\n"
            "data_by_mode = [df.loc[df['ship_mode'] == m, 'lead_days'].values for m in order_modes]\n"
            "axes[1].boxplot(data_by_mode, tick_labels=order_modes)\n"
            "axes[1].set_title('Corrected Order-to-Ship Delay (A1) by Ship Mode')\n"
            "axes[1].set_ylabel('Corrected Days')\n"
            "plt.tight_layout()\n"
            "fig.savefig(FIG_DIR / 'eda_delay_raw_vs_corrected.png', dpi=150)\n"
            "plt.close(fig)\n"
            "print('Saved eda_delay_raw_vs_corrected.png')\n"
        ),
    },
    {
        "cell_type": "markdown",
        "source": "## 3. Factory-to-Customer Distance by Route and Reallocation Potential\n",
    },
    {
        "cell_type": "code",
        "source": (
            "routes = df.groupby(['current_factory_name', 'state_province', 'region', 'ship_mode'], as_index=False).agg(\n"
            "    order_lines=('row_id', 'count'),\n"
            "    units=('units', 'sum'),\n"
            "    distance_mi=('distance_mi', 'mean'),\n"
            "    mean_lead_days=('lead_days', 'mean'),\n"
            "    gross_profit=('gross_profit', 'sum'),\n"
            ")\n"
            "routes['unit_miles'] = routes['units'] * routes['distance_mi']\n"
            "print('--- Top 10 Routes by Unit-Miles ---')\n"
            "print(routes.sort_values('unit_miles', ascending=False).head(10).to_string(index=False))\n\n"
            "fac_reg = df.groupby(['current_factory_name', 'region']).apply(\n"
            "    lambda s: (s['distance_mi'] * s['units']).sum() / s['units'].sum(),\n"
            "    include_groups=False,\n"
            ").unstack()\n"
            "print('\\n--- Unit-Weighted Distance (mi) by Factory x Region ---')\n"
            "print(fac_reg.round(1).to_string())\n\n"
            "fig, ax = plt.subplots(figsize=(9, 4.8))\n"
            "fac_reg.plot(kind='bar', ax=ax, colormap='viridis')\n"
            "ax.set_title('Unit-Weighted Great-Circle Distance by Current Factory & Region')\n"
            "ax.set_ylabel('Distance (miles)')\n"
            "ax.set_xlabel('Current Factory')\n"
            "plt.xticks(rotation=20, ha='right')\n"
            "plt.tight_layout()\n"
            "fig.savefig(FIG_DIR / 'eda_distance_by_factory_region.png', dpi=150)\n"
            "plt.close(fig)\n\n"
            "fig, ax = plt.subplots(figsize=(8, 4.8))\n"
            "for mode, color in zip(['Same Day', 'First Class', 'Second Class', 'Standard Class'], ['#0F766E', '#5B2A86', '#B45309', '#7A7F87']):\n"
            "    sub = df[df['ship_mode'] == mode]\n"
            "    ax.scatter(sub['distance_mi'], sub['lead_days'], alpha=0.2, s=12, label=mode, color=color)\n"
            "ax.set_title(f'Distance vs Corrected Order-to-Ship Delay (r = {corr_dist_delay:.4f})')\n"
            "ax.set_xlabel('Great-Circle Distance (miles)')\n"
            "ax.set_ylabel('Corrected Order-to-Ship Delay (days)')\n"
            "ax.legend()\n"
            "plt.tight_layout()\n"
            "fig.savefig(FIG_DIR / 'eda_distance_vs_delay_scatter.png', dpi=150)\n"
            "plt.close(fig)\n"
            "print('Saved eda_distance_by_factory_region.png and eda_distance_vs_delay_scatter.png')\n"
        ),
    },
    {
        "cell_type": "markdown",
        "source": (
            "## 4. Data Limitations\n\n"
            "1. **Corrupted raw dates (A1):** Raw `Ship Date - Order Date` spans 904–1,642 days; A1 correction is an empirical inference pending business confirmation.\n"
            "2. **Dispatch vs. delivery:** `Ship Date` records dispatch, not customer arrival. Distance correlation with corrected `lead_days` is near zero (`r ≈ 0.006`). Therefore, transit-time savings in the simulator rely on assumed transit speed (A2).\n"
            "3. **Missing operational & financial fields:** Freight rate, factory unit cost differences, plant capacity, and product-level plant compatibility are absent from the CSV and live in `config/assumptions.yaml`.\n"
            "4. **Severe product skew:** Chocolate accounts for 9,844 of 10,194 rows (96.56%); 7 Sugar/Other products have 10 or fewer rows (`min_support_lines = 30`).\n"
        ),
    },
]


def main() -> None:
    nb_cells = []
    ns: dict = {}
    for cell in CELLS:
        if cell["cell_type"] == "markdown":
            nb_cells.append(
                {
                    "cell_type": "markdown",
                    "metadata": {},
                    "source": cell["source"].splitlines(keepends=True),
                }
            )
        else:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                exec(compile(cell["source"], "<eda-cell>", "exec"), ns)
            out_text = buf.getvalue()
            outputs = []
            if out_text:
                outputs.append(
                    {
                        "name": "stdout",
                        "output_type": "stream",
                        "text": out_text.splitlines(keepends=True),
                    }
                )
            nb_cells.append(
                {
                    "cell_type": "code",
                    "execution_count": len(nb_cells) + 1,
                    "metadata": {},
                    "outputs": outputs,
                    "source": cell["source"].splitlines(keepends=True),
                }
            )

    nb = {
        "cells": nb_cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {
                "name": "python",
                "version": "3.12",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    nb_path = PROJECT_ROOT / "notebooks" / "eda.ipynb"
    nb_path.write_text(json.dumps(nb, indent=2), encoding="utf-8")
    print(f"Executed and wrote {nb_path}")


if __name__ == "__main__":
    main()
