# Electricity Price Tracker

**When is electricity cheapest in Europe, and how much can a business save by shifting its usage?**

This project turns 3 million hourly prices from 34 European countries into a clean database, a savings estimate, a price forecast and an interactive dashboard.

**[Open the live dashboard](https://maazhassan.com/data_analysis/)**

[![Dashboard](images/dashboard.png)](https://maazhassan.com/data_analysis/)

## Key findings

Based on wholesale prices from December 2025 to November 2026, for the 32 countries with complete data:

- **Midday is now the cheapest time** in 26 of 32 countries (12:00 or 13:00). The dearest hour is always in the evening, between 18:00 and 21:00.
- **The hour matters most in Hungary**, where the dearest hour costs 142 EUR/MWh more than the cheapest on average. In Norway the gap is only 27 EUR/MWh.
- **A typical day-shift business could save about 11%** of its wholesale energy cost by moving 30% of its usage to cheaper hours of the same day. In Germany, a business using 10 MWh per working day would save about 34,000 EUR a year.
- **Planning day by day pays off.** Using the same hours every day saves only about 7%.
- **The forecast beats a simple guess in all 32 countries.** Its error is typically 23% lower than assuming tomorrow will be like today. Planning with the forecast alone captures a median of 84% of the possible saving.

![Price gap map](images/price_gap_map.png)

![How the shape of the day changed](images/midday_shift.png)

![Savings by country](images/savings_by_country.png)

![Prices by month and hour](images/month_hour_heatmap.png)

![Forecast for one week](images/forecast_week.png)

## How it works

| Step | What happens | Where |
|---|---|---|
| Data | Downloads Ember's hourly prices and builds a DuckDB database | [`src/pipeline.py`](src/pipeline.py) |
| Quality | Checks missing hours, repeated rows and agreement with a second source | [`01_data_quality.ipynb`](notebooks/01_data_quality.ipynb) |
| Analysis | Finds the cheapest hours with SQL and calculates savings | [`02_cheapest_hours_and_savings.ipynb`](notebooks/02_cheapest_hours_and_savings.ipynb) |
| Forecast | Predicts the next day's 24 prices and tests the model on 12 months | [`03_price_forecast.ipynb`](notebooks/03_price_forecast.ipynb) |
| Dashboard | Map, forecast, price patterns and a savings calculator for each country | [`dashboard/index.html`](dashboard/index.html) |

A GitHub Actions workflow downloads new prices and rebuilds the dashboard every day.

**Tools:** Python, SQL (DuckDB), pandas, scikit-learn, matplotlib, JavaScript, GitHub Actions

## Run it yourself

```
pip install -r requirements.txt
python run.py
```

Then open `dashboard/index.html` in a browser, or use the [live version](https://maazhassan.com/data_analysis/). Use `python run.py --refresh` to get the newest prices.

## How the savings are calculated

- The example business works 08:00 to 18:00, Monday to Friday, and uses 10 MWh per working day.
- 30% of its use can move to any other hour of the same day. The other 70% stays where it is.
- Power never goes above 1.5 times the normal peak.
- The daily plan uses day-ahead prices, which are published the day before. The fixed timetable is chosen from the previous year's prices only.

## Limits

- These are wholesale prices. Network fees, taxes and supplier margins are not included, so the saving on a full bill is a smaller percentage.
- The savings apply only to a business that pays hourly market prices.
- The forecast uses past prices only. It does not know tomorrow's weather, so it misses some extreme prices.
- Ember averages countries that have several price zones, such as Italy, Norway and Sweden.

## Sources

Prices: [Ember](https://ember-energy.org/?p=3426), CC BY 4.0. Map: [Natural Earth](https://www.naturalearthdata.com/), public domain.
