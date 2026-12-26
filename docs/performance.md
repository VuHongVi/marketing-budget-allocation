# Performance

Choices about queries and storage, measured on this data with DuckDB 2.0.1 on a laptop. Median of 7 runs, rows from DuckDB's own profiler. Run them again with `python benchmarks/run_benchmarks.py`. The results are in [`results/benchmarks.json`](../results/benchmarks.json).

| Question | Option | Time | Read |
|---|---|---:|---:|
| Turn 27 channel columns into rows | **Cross join to the channel list, one scan** | 23 ms | 132,768 rows |
| | `UNION ALL` of nine queries | 19 ms | 1,194,831 rows |
| First and last active day of each channel | **Window function** | 18 ms | 2,389,662 rows |
| | `GROUP BY` and join back | 18 ms | 2,389,662 rows |
| One shop, one month, out of 10.5 million rows | **File sorted by shop and day** | **4 ms** | 1 row group |
| | One partition per month | 7 ms | 1 row group |
| | Unsorted file | 41 ms | 85 row groups |
| Daily run of the channel fact table | **Incremental, last 28 days** | | 3,243 rows written |
| | Full refresh | | 262,510 rows written |

## What this means for the models

**One scan instead of nine.** [`stg_conjura__channel_day`](../dbt/models/staging/stg_conjura__channel_day.sql) reads the source once. On this laptop the nine queries are just as fast, because DuckDB runs them side by side from memory. A cloud warehouse bills the bytes it reads, and there the difference is a factor of nine. The list of channels also lives in one seed, so a new channel is one line.

**The window function is there for the reader.** DuckDB rewrites the window into a group-by and a join by itself, so both versions read the table twice and take the same time. The window keeps the rule in one place.

**Sorting beats partitioning at this size.** Parquet keeps the smallest and largest value of every block of rows, so a sorted file lets the engine skip 84 of 85 blocks. Partitions do the same and add the cost of opening many small files. The fact tables are therefore written with `order by`.

**Incremental with a look-back.** Ad platforms restate the last days, so [`fct_channel_daily`](../dbt/models/marts/fct_channel_daily.sql) replaces the last 28 days on each run. GitHub runs the model twice and compares a fingerprint of the table: the second run must not change a single row.

## The same tables in a cloud warehouse

> These statements were **not run** for this project. They show how the choices above translate when the fact table has billions of rows.

BigQuery has no indexes. A partition limits the bytes that are read and billed, and clustering sorts the data within each partition:

```sql
create table marts.fct_channel_daily
partition by date_day                      -- every report filters on a period
cluster by brand_key, channel_key          -- the two columns with the most selective filters
as select * from intermediate.channel_day;
```

Snowflake cuts tables into micro-partitions by itself. A clustering key pays off for very large tables, in the range of terabytes, when queries scan far more than they return:

```sql
alter table marts.fct_channel_daily cluster by (brand_key, date_day);
```

In dbt the look-back becomes a list of partitions to replace, which is cheaper than a delete:

```sql
{{ config(
    materialized = 'incremental',
    incremental_strategy = 'insert_overwrite',
    partition_by = {'field': 'date_day', 'data_type': 'date', 'granularity': 'day'},
    cluster_by = ['brand_key', 'channel_key']
) }}
```
