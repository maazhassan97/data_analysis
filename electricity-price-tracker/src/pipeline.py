"""Download Ember's hourly price file and build a clean DuckDB database."""

import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DATABASE = PROCESSED / "electricity.duckdb"

BASE_URL = "https://files.ember-energy.org/public-downloads/price/outputs/"
HOURLY_FILE = "european_wholesale_electricity_price_data_hourly.zip"
DAILY_FILE = "european_wholesale_electricity_price_data_daily.csv"

# A country is compared with others only if it has at least this share of hours.
MIN_COVERAGE = 0.99


def download(refresh=False):
    """Fetch the source files. Files that already exist are kept unless refresh is True."""
    RAW.mkdir(parents=True, exist_ok=True)
    for name in (HOURLY_FILE, DAILY_FILE):
        path = RAW / name
        if path.exists() and not refresh:
            continue
        print("Downloading", name)
        request = Request(BASE_URL + name, headers={"User-Agent": "Mozilla/5.0"})
        with urlopen(request, timeout=300) as response:
            path.write_bytes(response.read())


def build_database():
    """Create the tables raw_prices, prices, period and countries."""
    PROCESSED.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RAW / HOURLY_FILE) as archive:
        csv_path = Path(archive.extract("all_countries.csv", PROCESSED))

    with duckdb.connect(str(DATABASE)) as con:
        con.execute(f"""
            CREATE OR REPLACE TABLE raw_prices AS
            SELECT * FROM read_csv(
                '{csv_path.as_posix()}', header = true,
                names = ['country', 'iso3', 'time_utc', 'time_local', 'price'])
        """)

        # Negative prices are real (more supply than demand), so they stay.
        con.execute("""
            CREATE OR REPLACE TABLE prices AS
            SELECT DISTINCT
                country, iso3, time_utc, time_local,
                CAST(time_local AS DATE) AS date_local,
                HOUR(time_local)         AS hour_local,
                ISODOW(time_local)       AS weekday,
                price
            FROM raw_prices
            WHERE price IS NOT NULL
        """)

        # Every country is judged on the same dates: the last 12 complete months.
        con.execute("""
            CREATE OR REPLACE TABLE period AS
            SELECT
                CAST(DATE_TRUNC('month', MAX(date_local)) - INTERVAL 1 YEAR AS DATE) AS start_date,
                CAST(DATE_TRUNC('month', MAX(date_local)) AS DATE)                   AS end_date
            FROM prices
        """)

        con.execute(f"""
            CREATE OR REPLACE TABLE countries AS
            SELECT
                p.country, p.iso3,
                COUNT(*) FILTER (WHERE p.date_local >= d.start_date AND p.date_local < d.end_date)
                    / (24 * DATE_DIFF('day', ANY_VALUE(d.start_date), ANY_VALUE(d.end_date))) AS coverage,
                coverage >= {MIN_COVERAGE} AS comparable
            FROM prices AS p CROSS JOIN period AS d
            GROUP BY p.country, p.iso3
        """)
        con.execute("DROP TABLE raw_prices")
    csv_path.unlink()


if __name__ == "__main__":
    download()
    build_database()
    print("Database ready:", DATABASE)
