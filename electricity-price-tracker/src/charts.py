"""Static charts for the README and notebooks."""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize

import analysis
from pipeline import ROOT

IMAGES = ROOT / "images"
RESULTS = ROOT / "results"

BLUE, ORANGE, INK, GREY, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"
BLUES = LinearSegmentedColormap.from_list(
    "blues", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
YEAR_COLORS = {2016: "#84b9f3", 2021: "#257de0", 2026: "#0e3d7e"}

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": GREY,
    "xtick.color": GREY, "ytick.color": GREY, "savefig.dpi": 160, "savefig.facecolor": "white",
})


def _clean(ax, grid="y"):
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=0.8)


def _heading(fig, title, subtitle, top):
    """Title and subtitle at the top left; the charts start below `top` (0 to 1)."""
    height = fig.get_figheight()
    fig.text(0.02, 1 - 0.18 / height, title, fontsize=15, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.52 / height, subtitle, fontsize=10.5, color=GREY, va="top")
    fig.subplots_adjust(top=top)


def _save(fig, name):
    IMAGES.mkdir(exist_ok=True)
    fig.savefig(IMAGES / name)
    return fig


def _period_text():
    start, end = analysis.get_period()
    return f"{start:%b %Y} to {end - pd.Timedelta(days=1):%b %Y}"


def price_gap_map():
    gaps = analysis.cheapest_and_dearest().set_index("iso3")
    world = json.loads((ROOT / "assets" / "europe_map.json").read_text())
    norm = Normalize(0, np.ceil(gaps["gap"].max() / 10) * 10)

    fig, ax = plt.subplots(figsize=(9, 9.4))
    for country in world["countries"]:
        known = country["iso3"] in gaps.index
        color = BLUES(norm(gaps.loc[country["iso3"], "gap"])) if known else "#efefef"
        ax.add_collection(PolyCollection(country["rings"], facecolors=[color], edgecolors="white", linewidths=0.7))
    ax.set_xlim(0, 960)
    ax.set_ylim(980, 20)
    ax.set_aspect("equal")
    ax.axis("off")
    _heading(fig, "Where the time of day matters most",
             f"Average price gap between the dearest and cheapest hour, EUR per MWh, {_period_text()}", 0.92)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.09)
    scale = fig.add_axes([0.05, 0.055, 0.35, 0.014])
    bar = fig.colorbar(plt.cm.ScalarMappable(norm, BLUES), cax=scale, orientation="horizontal")
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0)
    fig.text(0.44, 0.052, "Grey: no data, or too many missing hours", color=GREY, fontsize=9)
    return _save(fig, "price_gap_map.png")


def midday_shift(countries=("Germany", "Spain", "Netherlands", "Poland")):
    """How the shape of the day changed: price of each hour compared with that year's average."""
    data = analysis.query("""
        SELECT country, YEAR(date_local) AS year, hour_local, AVG(price) AS price
        FROM prices
        WHERE YEAR(date_local) IN (2016, 2021, 2026)
        GROUP BY ALL ORDER BY country, year, hour_local
    """)
    data["index"] = 100 * data["price"] / data.groupby(["country", "year"])["price"].transform("mean")

    fig, axes = plt.subplots(2, 2, figsize=(10, 7.6), sharex=True, sharey=True)
    for ax, country in zip(axes.flat, countries):
        for year, color in YEAR_COLORS.items():
            line = data[(data["country"] == country) & (data["year"] == year)]
            ax.plot(line["hour_local"], line["index"], color=color, linewidth=2, label=str(year))
        ax.axhline(100, color="#c2c2c2", linewidth=1)
        ax.set_title(country, loc="left", fontsize=11, fontweight="bold")
        ax.set_xticks(range(0, 24, 4), [f"{h:02d}:00" for h in range(0, 24, 4)])
        _clean(ax)
    for ax in axes[:, 0]:
        ax.set_ylabel("Year average = 100")
    _heading(fig, "Midday used to be expensive. Now it is the cheapest time.",
             "Average price by local hour, compared with the average of that year (2026: data so far)", 0.83)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.012, 0.905), ncols=3, frameon=False)
    fig.subplots_adjust(left=0.08, right=0.98, bottom=0.06, hspace=0.22, wspace=0.06)
    return _save(fig, "midday_shift.png")


def month_hour_heatmap(countries=("Germany", "Spain", "Poland", "Norway")):
    data = analysis.query("""
        SELECT p.country, DATE_TRUNC('month', p.date_local) AS month, p.hour_local, AVG(p.price) AS price
        FROM prices AS p CROSS JOIN period AS d
        WHERE p.date_local >= d.start_date AND p.date_local < d.end_date
        GROUP BY ALL
    """)
    data = data[data["country"].isin(countries)]
    norm = Normalize(min(0, data["price"].min()), data["price"].max())

    fig, axes = plt.subplots(2, 2, figsize=(10, 7.8), sharex=True, sharey=True)
    for ax, country in zip(axes.flat, countries):
        grid = data[data["country"] == country].pivot(index="month", columns="hour_local", values="price")
        image = ax.pcolormesh(grid.to_numpy(), cmap=BLUES, norm=norm, edgecolors="white", linewidth=0.6)
        ax.set_yticks(np.arange(12) + 0.5, [f"{m:%b %y}" for m in pd.to_datetime(grid.index)], fontsize=8.5)
        ax.set_xticks(np.arange(0, 24, 4) + 0.5, [f"{h:02d}:00" for h in range(0, 24, 4)])
        ax.set_title(country, loc="left", fontsize=11, fontweight="bold")
        _clean(ax, grid=None)
    axes[0, 0].invert_yaxis()
    _heading(fig, "Cheap midday power runs from spring to autumn, but not in Norway",
             "Average price by month and local hour, EUR per MWh. Darker is more expensive.", 0.86)
    fig.subplots_adjust(left=0.08, right=0.89, bottom=0.06, hspace=0.2, wspace=0.05)
    bar = fig.colorbar(image, cax=fig.add_axes([0.915, 0.06, 0.014, 0.8]))
    bar.outline.set_visible(False)
    bar.ax.tick_params(length=0)
    return _save(fig, "month_hour_heatmap.png")


def savings_by_country(savings, profile="Day shift (08:00-18:00)"):
    data = savings[savings["profile"] == profile].sort_values("percent_daily_plan")
    y = np.arange(len(data))

    fig, ax = plt.subplots(figsize=(9, 10))
    ax.hlines(y, data["percent_fixed_timetable"], data["percent_daily_plan"], color="#c2c2c2", linewidth=2)
    ax.scatter(data["percent_fixed_timetable"], y, s=60, color=ORANGE, zorder=3,
               label="Same hours every day, chosen from last year's prices")
    ax.scatter(data["percent_daily_plan"], y, s=60, color=BLUE, zorder=3,
               label="New plan each day, from published prices")
    for position, value in zip(y, data["percent_daily_plan"]):
        ax.text(value + 0.35, position, f"{value:.0f}%", va="center", fontsize=9)
    ax.set_yticks(y, data["country"], color=INK)
    ax.set_xlim(0, data["percent_daily_plan"].max() + 2)
    ax.set_ylim(-0.8, len(data) - 0.2)
    ax.set_xlabel("Saving on wholesale energy cost, %")
    _clean(ax, grid="x")
    _heading(fig, "What a day-shift business saves by moving 30% of its usage",
             f"Working hours 08:00 to 18:00, Monday to Friday, {_period_text()}", 0.87)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.928), ncols=2, frameon=False)
    fig.subplots_adjust(left=0.19, right=0.98, bottom=0.06)
    return _save(fig, "savings_by_country.png")


def forecast_week():
    """The last full week of the test period in Germany, forecast against actual prices."""
    data = pd.read_csv(RESULTS / "forecast_backtest_germany.csv", parse_dates=["date"])
    last_sunday = data.loc[data["date"].dt.dayofweek == 6, "date"].max()
    week = data[(data["date"] > last_sunday - pd.Timedelta(days=7)) & (data["date"] <= last_sunday)]
    time = week["date"] + pd.to_timedelta(week["hour"], unit="h")

    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(time, week["actual"], color=BLUE, linewidth=2, label="Actual price")
    ax.plot(time, week["model"], color=ORANGE, linewidth=2, label="Forecast made the day before")
    days = pd.date_range(week["date"].min(), periods=7)
    ax.set_xticks(days, [f"{d:%a} {d.day} {d:%b}" for d in days], ha="left")
    ax.set_ylabel("EUR per MWh")
    ax.margins(x=0.01)
    _clean(ax)
    _heading(fig, "The forecast follows the daily rhythm, but misses some extremes",
             "Germany, last full week of the test period", 0.77)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.012, 0.865), ncols=2, frameon=False)
    fig.subplots_adjust(left=0.07, right=0.98, bottom=0.09)
    return _save(fig, "forecast_week.png")
