"""Cleaning, postal code padding, and assumption A1 date correction."""

from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

SHIP_DATE_OFFSET_DAYS = 2000
VALID_LEAD_MIN_DAYS = 0
VALID_LEAD_MAX_DAYS = 7


def _subtract_years(dates: pd.Series, years_back: pd.Series) -> pd.Series:
    """Shift each timestamp back by an integer number of calendar years."""
    shifted = []
    for dt, delta in zip(dates, years_back):
        target_year = dt.year - int(delta)
        try:
            shifted.append(dt.replace(year=target_year))
        except ValueError:
            shifted.append(dt.replace(year=target_year, day=28))
    return pd.Series(shifted, index=dates.index)


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw orders, standardize column names, pad US postal codes, and apply A1."""
    out = df.copy()

    order_date = pd.to_datetime(out["Order Date"], format="%d-%m-%Y")
    ship_date = pd.to_datetime(out["Ship Date"], format="%d-%m-%Y")
    order_id_year = out["Order ID"].astype(str).str.split("-").str[1].astype(int)

    raw_lead_days = (ship_date - order_date).dt.days
    corrected_order_date = _subtract_years(order_date, order_date.dt.year - order_id_year)
    corrected_ship_date = ship_date - pd.Timedelta(days=SHIP_DATE_OFFSET_DAYS)
    lead_days = (corrected_ship_date - corrected_order_date).dt.days
    lead_flag = (lead_days < VALID_LEAD_MIN_DAYS) | (lead_days > VALID_LEAD_MAX_DAYS)

    flagged_count = int(lead_flag.sum())
    if flagged_count > 0:
        logger.info("Flagged %d rows with corrected lead_days outside 0-7.", flagged_count)

    postal = out["Postal Code"].astype(str).str.strip()
    us_short = (out["Country/Region"] == "United States") & (postal.str.len() == 4)
    postal = postal.where(~us_short, postal.str.zfill(5))

    cleaned = pd.DataFrame(
        {
            "row_id": out["Row ID"].astype(int),
            "order_id": out["Order ID"].astype(str),
            "order_id_year": order_id_year.astype(int),
            "order_date": order_date,
            "ship_date": ship_date,
            "corrected_order_date": corrected_order_date,
            "corrected_ship_date": corrected_ship_date,
            "raw_lead_days": raw_lead_days.astype(int),
            "lead_days": lead_days.astype(int),
            "lead_flag": lead_flag.astype(bool),
            "ship_mode": out["Ship Mode"].astype(str),
            "customer_id": out["Customer ID"].astype(str),
            "country": out["Country/Region"].astype(str),
            "city": out["City"].astype(str),
            "state_province": out["State/Province"].astype(str),
            "postal_code": postal.astype(str),
            "division": out["Division"].astype(str),
            "region": out["Region"].astype(str),
            "product_id": out["Product ID"].astype(str),
            "product_name": out["Product Name"].astype(str),
            "sales": out["Sales"].astype(float),
            "units": out["Units"].astype(int),
            "cost": out["Cost"].astype(float),
            "gross_profit": out["Gross Profit"].astype(float),
        },
        index=out.index,
    )
    return cleaned
