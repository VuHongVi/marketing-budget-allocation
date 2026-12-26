"""Load the raw CSV into DuckDB exactly as delivered: every column stays text.

Casting happens in the dbt staging layer, where it is tested. Keeping the raw table untyped means a
bad value shows up as a failing test instead of a silently dropped row.

Run:  python ingestion/load_raw.py
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.environ.get("BUDGET_DB", ROOT / "data" / "warehouse.duckdb"))
CSV = ROOT / "data" / "raw" / "conjura_mmm_data.csv"


def main() -> None:
    with duckdb.connect(str(DATABASE)) as connection:
        connection.execute("create schema if not exists raw")
        connection.execute(
            """
            create or replace table raw.conjura_mmm_daily as
            select *, current_timestamp as _loaded_at
            from read_csv(?, header = true, all_varchar = true)
            """,
            [CSV.as_posix()],
        )
        rows = connection.execute("select count(*) from raw.conjura_mmm_daily").fetchone()[0]
    print(f"raw.conjura_mmm_daily: {rows:,} rows")


if __name__ == "__main__":
    main()
