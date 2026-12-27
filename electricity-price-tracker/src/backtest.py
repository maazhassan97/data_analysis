"""Test the forecast on the last 12 complete months and save the results.

Takes a few minutes, so it is run on demand and not in the daily update.
"""

import pandas as pd
from joblib import Parallel, delayed

import analysis
import forecast
from pipeline import ROOT

RESULTS = ROOT / "results"
SAMPLE_COUNTRY = "Germany"
PROFILE = "Day shift (08:00-18:00)"


def test_country(country, start, end):
    matrix = analysis.daily_matrix(country)
    result = forecast.backtest(matrix, start, end)
    errors = forecast.mean_absolute_errors(result)

    # How much of the possible saving do we get if we plan with the forecast?
    actual = analysis.working_days(result["actual"].unstack(), start, end)
    predicted = result["model"].unstack().loc[actual.index].to_numpy()
    actual = actual.to_numpy()
    use = analysis.normal_use(analysis.PROFILES[PROFILE])
    before = (actual * use).sum()
    best = before - (actual * analysis.shifted_use(actual, use)).sum()
    with_forecast = before - (actual * analysis.shifted_use(predicted, use)).sum()

    summary = {
        "country": country,
        "average_price": result["actual"].mean(),
        **{f"error_{name}": value for name, value in errors.items()},
        "percent_of_saving_captured": 100 * with_forecast / best,
    }
    return summary, result


def run():
    RESULTS.mkdir(exist_ok=True)
    start, end = analysis.get_period()
    countries = analysis.query("SELECT country FROM countries WHERE comparable ORDER BY country")["country"]
    output = Parallel(n_jobs=-1)(delayed(test_country)(c, start, end) for c in countries)

    accuracy = pd.DataFrame([summary for summary, _ in output])
    accuracy.round(2).to_csv(RESULTS / "forecast_accuracy.csv", index=False)
    for summary, result in output:
        if summary["country"] == SAMPLE_COUNTRY:
            result.round(2).to_csv(RESULTS / "forecast_backtest_germany.csv")
    return accuracy


if __name__ == "__main__":
    print(run().round(1).to_string(index=False))
