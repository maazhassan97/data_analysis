"""Price patterns and savings from shifting electricity use."""

import duckdb
import numpy as np
import pandas as pd

from pipeline import DATABASE

# The example business: how it uses electricity on a working day.
DAILY_USE_MWH = 10          # total use per working day
FLEXIBLE_SHARE = 0.30       # share of use that can move to another hour of the same day
MAX_POWER_FACTOR = 1.5      # power may rise to 1.5 times the normal peak

PROFILES = {
    "Day shift (08:00-18:00)": range(8, 18),
    "Two shifts (06:00-22:00)": range(6, 22),
    "Round the clock": range(24),
}


def query(sql, params=None):
    with duckdb.connect(str(DATABASE), read_only=True) as con:
        return con.execute(sql, params or []).df()


def get_period():
    row = query("SELECT start_date, end_date FROM period").iloc[0]
    return pd.Timestamp(row["start_date"]), pd.Timestamp(row["end_date"])


def hourly_profile():
    """Average price per country and local hour in the study period."""
    return query("""
        SELECT p.country, p.iso3, p.hour_local, AVG(p.price) AS avg_price
        FROM prices AS p
        JOIN countries AS c USING (country)
        CROSS JOIN period AS d
        WHERE c.comparable AND p.date_local >= d.start_date AND p.date_local < d.end_date
        GROUP BY ALL
        ORDER BY p.country, p.hour_local
    """)


def cheapest_and_dearest():
    """Cheapest and dearest hour of the day in each country, and the gap between them."""
    return query("""
        WITH hourly AS (
            SELECT p.country, p.iso3, p.hour_local, AVG(p.price) AS avg_price
            FROM prices AS p
            JOIN countries AS c USING (country)
            CROSS JOIN period AS d
            WHERE c.comparable AND p.date_local >= d.start_date AND p.date_local < d.end_date
            GROUP BY ALL
        )
        SELECT
            country, iso3,
            ARG_MIN(hour_local, avg_price)  AS cheapest_hour,
            MIN(avg_price)                  AS cheapest_price,
            ARG_MAX(hour_local, avg_price)  AS dearest_hour,
            MAX(avg_price)                  AS dearest_price,
            MAX(avg_price) - MIN(avg_price) AS gap
        FROM hourly
        GROUP BY country, iso3
        ORDER BY gap DESC
    """)


def daily_matrix(country):
    """Prices as a table with one row per local day and one column per hour."""
    prices = query(
        "SELECT date_local, hour_local, AVG(price) AS price FROM prices WHERE country = ? GROUP BY ALL",
        [country],
    )
    matrix = prices.pivot(index="date_local", columns="hour_local", values="price")
    matrix.index = pd.to_datetime(matrix.index)
    return matrix.sort_index().reindex(columns=range(24))


def normal_use(hours):
    """MWh used in each hour of a working day, spread evenly over the opening hours."""
    use = np.zeros(24)
    use[list(hours)] = DAILY_USE_MWH / len(hours)
    return use


def shifted_use(guide_prices, use, flexible_share=FLEXIBLE_SHARE):
    """Move the flexible share of `use` into the cheapest hours of each day.

    guide_prices has one row per day. The fixed share stays where it is, and
    no hour may go above the power limit. Returns MWh per day and hour.
    """
    fixed = (1 - flexible_share) * use
    room = MAX_POWER_FACTOR * use.max() - fixed
    order = np.argsort(guide_prices, axis=1, kind="stable")
    room_sorted = room[order]
    filled_before = np.cumsum(room_sorted, axis=1) - room_sorted
    moved_sorted = np.clip(flexible_share * use.sum() - filled_before, 0, room_sorted)
    moved = np.zeros_like(moved_sorted)
    np.put_along_axis(moved, order, moved_sorted, axis=1)
    return fixed + moved


def working_days(matrix, start, end):
    """Complete Monday-to-Friday rows between start (included) and end (excluded)."""
    rows = matrix[(matrix.index >= start) & (matrix.index < end) & (matrix.index.dayofweek < 5)]
    return rows.dropna()


def savings_for(matrix, hours, start, end, flexible_share=FLEXIBLE_SHARE):
    """Yearly energy cost before and after shifting, in EUR.

    daily plan:      follows each day's published day-ahead prices
    fixed timetable: the same hours every day, chosen from the previous 12 months
    """
    days = working_days(matrix, start, end)
    previous = working_days(matrix, start - pd.DateOffset(years=1), start)
    prices, use = days.to_numpy(), normal_use(hours)

    before = (prices * use).sum()
    daily = (prices * shifted_use(prices, use, flexible_share)).sum()
    result = {"working_days": len(days), "cost_before": before, "saving_daily_plan": before - daily}

    if len(previous) >= 200:
        guide = np.broadcast_to(previous.mean().to_numpy(), prices.shape)
        fixed = (prices * shifted_use(guide, use, flexible_share)).sum()
        result["saving_fixed_timetable"] = before - fixed
    else:
        result["saving_fixed_timetable"] = np.nan
    return result


def savings_table(matrices):
    """Savings for every country and business type."""
    start, end = get_period()
    rows = [
        {"country": country, "profile": profile, **savings_for(matrix, hours, start, end)}
        for country, matrix in matrices.items()
        for profile, hours in PROFILES.items()
    ]
    table = pd.DataFrame(rows)
    table["percent_daily_plan"] = 100 * table["saving_daily_plan"] / table["cost_before"]
    table["percent_fixed_timetable"] = 100 * table["saving_fixed_timetable"] / table["cost_before"]
    return table


def load_matrices():
    countries = query("SELECT country FROM countries WHERE comparable ORDER BY country")["country"]
    return {country: daily_matrix(country) for country in countries}
