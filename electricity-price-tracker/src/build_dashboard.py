"""Build the interactive dashboard as one self-contained HTML file."""

import json

import pandas as pd

import analysis
import forecast
from pipeline import ROOT

TEMPLATE = ROOT / "src" / "dashboard_template.html"
OUTPUT = ROOT / "dashboard" / "index.html"
ACCURACY = ROOT / "results" / "forecast_accuracy.csv"


def _numbers(values, digits=1):
    return [None if pd.isna(v) else round(float(v), digits) for v in values]


def country_data(row, start, end, error):
    matrix = analysis.daily_matrix(row.country)
    year = matrix.reindex(pd.date_range(start, end, inclusive="left"))
    previous = analysis.working_days(matrix, start - pd.DateOffset(years=1), start)
    forecast_day, prediction = forecast.forecast_next_day(matrix)
    recent = matrix.loc[matrix.index < forecast_day].tail(2)

    return {
        "name": row.country,
        "iso3": row.iso3,
        "gap": round(row.gap, 1),
        "cheapest": [int(row.cheapest_hour), round(row.cheapest_price, 1)],
        "dearest": [int(row.dearest_hour), round(row.dearest_price, 1)],
        "negativeHours": int((year < 0).sum().sum()),
        "profile": _numbers(year.mean()),
        "months": [_numbers(r) for r in year.groupby(year.index.to_period("M")).mean().to_numpy()],
        # Tenths of a euro as whole numbers, to keep the file small.
        "prices": [None if pd.isna(v) else round(v * 10) for v in year.to_numpy().ravel()],
        "lastYear": _numbers(previous.mean(), 3) if len(previous) >= 200 else None,
        "recentDays": [f"{d:%Y-%m-%d}" for d in recent.index],
        "recent": _numbers(recent.to_numpy().ravel()),
        "forecastDay": f"{forecast_day:%Y-%m-%d}",
        "forecast": _numbers(prediction),
        "forecastError": round(float(error), 1),
    }


def build():
    start, end = analysis.get_period()
    errors = pd.read_csv(ACCURACY).set_index("country")["error_model"]
    gaps = analysis.cheapest_and_dearest()

    data = {
        "start": f"{start:%Y-%m-%d}",
        "days": (end - start).days,
        "months": [f"{m:%b %y}" for m in pd.date_range(start, end, freq="MS", inclusive="left")],
        "period": f"{start:%B %Y} to {end - pd.Timedelta(days=1):%B %Y}",
        "maxPowerFactor": analysis.MAX_POWER_FACTOR,
        "countries": [
            country_data(row, start, end, errors.get(row.country, float("nan")))
            for row in gaps.sort_values("country").itertuples()
        ],
        "map": json.loads((ROOT / "assets" / "europe_map.json").read_text()),
    }
    text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", text), encoding="utf-8")
    return OUTPUT


if __name__ == "__main__":
    print("Dashboard ready:", build())
