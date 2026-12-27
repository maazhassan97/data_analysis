"""Run the whole project: data, savings, charts and dashboard.

python run.py              use the data already downloaded, or download it the first time
python run.py --refresh    download the newest prices first
python run.py --backtest   also test the forecast again (takes a few minutes)
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import matplotlib

matplotlib.use("Agg")

import analysis
import backtest
import build_dashboard
import charts
import pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true", help="download the newest prices")
    parser.add_argument("--backtest", action="store_true", help="test the forecast again")
    args = parser.parse_args()

    print("1/4 Preparing the data")
    pipeline.download(refresh=args.refresh)
    pipeline.build_database()

    if args.backtest:
        print("    Testing the forecast")
        backtest.run()

    print("2/4 Calculating savings")
    savings = analysis.savings_table(analysis.load_matrices())
    backtest.RESULTS.mkdir(exist_ok=True)
    savings.round(2).to_csv(backtest.RESULTS / "savings_by_country.csv", index=False)

    print("3/4 Drawing charts")
    charts.price_gap_map()
    charts.midday_shift()
    charts.month_hour_heatmap()
    charts.savings_by_country(savings)
    charts.forecast_week()

    print("4/4 Building the dashboard")
    print("Done. Open", build_dashboard.build())


if __name__ == "__main__":
    main()
