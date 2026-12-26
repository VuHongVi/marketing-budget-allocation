"""Build dbt/seeds/seed_fx_monthly.csv: US dollars per unit of each currency in the data, by month.

Sources
- European Central Bank, monthly average reference rates (EUR base), crossed through USD.
- World Bank indicator PA.NUS.FCRF (annual average) for the Chilean peso, which the ECB does not
  publish. One of the 93 brands reports in CLP.

The seed is committed, so the pipeline does not need these services. Re-run only to extend dates.
Run:  python ingestion/build_fx_seed.py
"""

from __future__ import annotations

import csv
import io
import json
import urllib.request
from pathlib import Path

SEED = Path(__file__).resolve().parents[1] / "dbt" / "seeds" / "seed_fx_monthly.csv"
ECB = (
    "https://data-api.ecb.europa.eu/service/data/EXR/M.USD+GBP+AUD+CAD+CHF+DKK+HKD+JPY+NOK+NZD+SEK+ZAR.EUR.SP00.A"
    "?startPeriod=2019-07&endPeriod=2024-06&format=csvdata"
)
WORLD_BANK = "https://api.worldbank.org/v2/country/CHL/indicator/PA.NUS.FCRF?format=json&date=2019:2024"


def get(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "portfolio-pipeline"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8")


def main() -> None:
    per_euro: dict[tuple[str, str], float] = {
        (row["CURRENCY"], row["TIME_PERIOD"]): float(row["OBS_VALUE"])
        for row in csv.DictReader(io.StringIO(get(ECB)))
    }
    months = sorted({month for _, month in per_euro})
    clp_per_usd = {row["date"]: row["value"] for row in json.loads(get(WORLD_BANK))[1]}
    rows = []
    for month in months:
        usd_per_euro = per_euro[("USD", month)]
        rates = {"USD": (1.0, "base"), "EUR": (usd_per_euro, "ECB")}
        rates |= {
            currency: (usd_per_euro / per_euro[(currency, month)], "ECB")
            for currency in ("GBP", "AUD", "CAD", "CHF", "DKK", "HKD", "JPY", "NOK", "NZD", "SEK", "ZAR")
        }
        rates["CLP"] = (1 / clp_per_usd[month[:4]], "World Bank annual average")
        rows += [
            (currency, f"{month}-01", f"{rate:.8f}", source)
            for currency, (rate, source) in sorted(rates.items())
        ]
    with SEED.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["currency_code", "month_start", "usd_per_unit", "rate_source"])
        writer.writerows(rows)
    print(f"{SEED.name}: {len(rows)} rows, {months[0]} to {months[-1]}")


if __name__ == "__main__":
    main()
