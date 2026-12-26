"""Print row count and content hash of a table. Row order does not matter.

Run:  python ci/table_fingerprint.py marts.fct_channel_daily
"""

import os
import sys

import duckdb

with duckdb.connect(os.environ.get("BUDGET_DB", "data/warehouse.duckdb"), read_only=True) as connection:
    query = f"select count(*), sum(cast(hash(t) as hugeint)) from {sys.argv[1]} as t"
    print(sys.argv[1], *connection.execute(query).fetchone())
