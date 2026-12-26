"""Measure the four storage and query choices described in docs/performance.md.

Run:  python benchmarks/run_benchmarks.py

Uses the real tables, multiplied where the original is too small to show a difference. Each query
runs several times and the median counts. Rows scanned come from DuckDB's own profiler.
"""

from __future__ import annotations

import json
import shutil
import statistics
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "warehouse.duckdb"
SCRATCH = ROOT / "data" / "benchmark"
RESULT = ROOT / "results" / "benchmarks.json"
CHANNELS = [
    "google_paid_search", "google_shopping", "google_pmax", "google_display", "google_video",
    "meta_facebook", "meta_instagram", "meta_other", "tiktok",
]  # fmt: skip
COPIES = 40  # 262 thousand rows x 40 = 10.5 million


def measure(connection: duckdb.DuckDBPyConnection, query: str, repeats: int = 7) -> dict:
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        connection.execute(query).fetchall()
        times.append(time.perf_counter() - started)
    explained = connection.execute(f"explain (analyze, format json) {query}").fetchall()[0][1]
    profile = json.loads(explained)["query"]
    return {
        "milliseconds": round(1000 * statistics.median(times), 1),
        "rows_scanned": profile["total_rows_scanned"],
        "row_groups_scanned": profile["total_row_groups_scanned"],
    }


def unpivot(connection) -> dict:
    """27 channel columns to rows: one scan with a cross join, or nine scans with UNION ALL."""
    whens = " ".join(f"when '{c}' then cast(raw.{c}_spend as double)" for c in CHANNELS)
    keys = "mmm_timeseries_id as series_id, date_day"
    one = f"""
        select count(*), sum(spend) from (
            select {keys}, channel_key, case channel_key {whens} end as spend
            from raw.conjura_mmm_daily as raw cross join reference.seed_channels
        )"""
    parts = " union all ".join(
        f"select {keys}, '{c}' as channel_key, cast({c}_spend as double) as spend from raw.conjura_mmm_daily"
        for c in CHANNELS
    )
    nine = f"select count(*), sum(spend) from ({parts})"
    assert connection.execute(one).fetchone()[0] == connection.execute(nine).fetchone()[0]
    return {
        "cross_join_one_scan": measure(connection, one),
        "union_all_nine_scans": measure(connection, nine),
    }


def window_or_join(connection) -> dict:
    """First and last active day per series and channel: window function or GROUP BY plus join."""
    source = "intermediate.int_channel_day__classified"
    window = f"""
        select count(*), sum(date_diff('day', first_day, last_day)) from (
            select
                min(case when spend_local > 0 then date_day end) over series_channel as first_day,
                max(case when spend_local > 0 then date_day end) over series_channel as last_day
            from {source}
            window series_channel as (partition by series_id, channel_key)
        )"""
    join = f"""
        select count(*), sum(date_diff('day', first_day, last_day)) from {source} as detail
        inner join (
            select
                series_id, channel_key,
                min(case when spend_local > 0 then date_day end) as first_day,
                max(case when spend_local > 0 then date_day end) as last_day
            from {source} group by 1, 2
        ) as limits using (series_id, channel_key)"""
    assert connection.execute(window).fetchone() == connection.execute(join).fetchone()
    return {"window_function": measure(connection, window), "group_by_and_join": measure(connection, join)}


def file_layout(connection) -> dict:
    """One business, one month, from 10 million rows stored in three ways."""
    shutil.rmtree(SCRATCH, ignore_errors=True)
    SCRATCH.mkdir(parents=True)
    big = f"""
        select fact.brand_key || '-' || copy as brand_key, fact.date_day, fact.channel_key, fact.spend_usd,
            fact.clicks, fact.impressions, strftime(fact.date_day, '%Y-%m') as month
        from marts.fct_channel_daily as fact cross join range({COPIES}) as copies(copy)"""
    connection.execute(f"create temp table big as {big}")
    path = SCRATCH.as_posix()
    connection.execute(
        f"copy (select * from big order by hash(brand_key, date_day)) to '{path}/random.parquet'"
    )
    connection.execute(f"copy (select * from big order by brand_key, date_day) to '{path}/sorted.parquet'")
    connection.execute(f"""
        copy (select * from big order by brand_key, date_day)
        to '{path}/by_month' (format parquet, partition_by (month))""")
    brand, month = connection.execute(
        "select brand_key, max(month) from big group by 1 order by 1 limit 1"
    ).fetchone()
    question = f"""
        select sum(spend_usd), sum(clicks) from {{source}}
        where brand_key = '{brand}' and date_day between date '{month}-01' and last_day(date '{month}-01')"""
    pruned = f"{question} and month = '{month}'"
    unsorted_file = question.format(source=f"read_parquet('{path}/random.parquet')")
    sorted_file = question.format(source=f"read_parquet('{path}/sorted.parquet')")
    partitions = pruned.format(
        source=f"read_parquet('{path}/by_month/**/*.parquet', hive_partitioning = true)"
    )
    result = {
        "n_rows": connection.execute("select count(*) from big").fetchone()[0],
        "unsorted_file": measure(connection, unsorted_file),
        "sorted_file": measure(connection, sorted_file),
        "monthly_partitions": measure(connection, partitions),
    }
    answers = {connection.execute(q).fetchone()[1] for q in (unsorted_file, sorted_file, partitions)}
    assert len(answers) == 1, "the layouts must give the same answer"
    shutil.rmtree(SCRATCH)
    return result


def incremental(connection) -> dict:
    """Rows written per run of fct_channel_daily: everything, or only the last 28 days."""
    total, recent = connection.execute("""
        with last_day as (select max(date_day) as date_day from marts.fct_channel_daily)
        select count(*), count(*) filter (where fact.date_day > last_day.date_day - interval 28 day)
        from marts.fct_channel_daily as fact cross join last_day
    """).fetchone()
    return {"rows_full_refresh": total, "rows_incremental_run": recent}


def main() -> None:
    with duckdb.connect() as connection:
        connection.execute(f"attach '{DATABASE.as_posix()}' as warehouse (read_only)")
        connection.execute("use warehouse")
        results = {
            "duckdb_version": duckdb.__version__,
            "unpivot": unpivot(connection),
            "window_or_join": window_or_join(connection),
            "file_layout": file_layout(connection),
            "incremental": incremental(connection),
        }
    RESULT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
