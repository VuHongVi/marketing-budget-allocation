"""Copy the tables that Power BI reads to powerbi/data, together with the dbt test results.

Run:  python -m budget_allocation.export [run_results.json ...]

The test results come from dbt itself. The report shows them, so a reader can see which checks the
numbers on the page have passed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

from .config import DATABASE, ROOT

TARGET = ROOT / "powerbi" / "data"
MANIFEST = ROOT / "dbt" / "target" / "manifest.json"
TABLES = [
    "dim_brand", "dim_channel", "dim_channel_group", "dim_date", "dim_strategy", "dim_shift_cap",
    "fct_sales_daily", "fct_channel_daily", "fct_brand_baseline", "fct_channel_response",
    "fct_response_draw", "fct_budget_plan", "fct_plan_gain", "fct_plan_gain_draw", "fct_channel_switch",
    "fct_geo_test_design", "dim_territory", "mart_portfolio_gain", "mart_switch_ratio",
    "mart_event_study", "mart_forecast_accuracy", "mart_order_reconciliation", "mart_data_quality_issue",
]  # fmt: skip


def export_tables() -> None:
    TARGET.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        for name in TABLES:
            path = (TARGET / f"{name}.parquet").as_posix()
            query = f"from marts.{name} order by all"  # a fixed order: unchanged data gives an unchanged file
            connection.execute(f"copy ({query}) to '{path}' (format parquet, compression zstd)")


def label(kind: str, check: str, table: str, column: str = "") -> dict:
    return {"test_kind": kind, "check_name": check, "model_name": table, "column_name": column}


def describe_test(unique_id: str, manifest: dict) -> dict | None:
    """Name, kind and subject of one test. None for models and seeds."""
    if unique_id in manifest.get("unit_tests", {}):
        node = manifest["unit_tests"][unique_id]
        return label("Unit test", node["name"], node["model"])
    node = manifest["nodes"].get(unique_id)
    if node is None or node["resource_type"] != "test":
        return None
    generic = node.get("test_metadata")
    if generic:
        table, column = (node.get("attached_node") or "").split(".")[-1], node.get("column_name") or ""
        return label("Column test" if column else "Table test", generic["name"], table, column)
    parents = [parent.split(".")[-1] for parent in node["depends_on"]["nodes"]]
    return label("Business rule", node["name"], ", ".join(parents))


def export_test_results(paths: list[Path]) -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records = {}
    for path in paths:
        for result in json.loads(path.read_text(encoding="utf-8"))["results"]:
            test = describe_test(result["unique_id"], manifest)
            if test:
                records[result["unique_id"]] = test | {
                    "status": result["status"],
                    "n_failures": int(result.get("failures") or 0),
                    "seconds": float(result["execution_time"]),
                }
    pd.DataFrame(list(records.values())).to_parquet(TARGET / "dbt_test_result.parquet", index=False)
    print(f"{len(records)} dbt test results exported")


def main() -> None:
    export_tables()
    if len(sys.argv) > 1:
        export_test_results([Path(argument) for argument in sys.argv[1:]])
    size = sum(path.stat().st_size for path in TARGET.glob("*.parquet")) / 1e6
    print(f"{len(TABLES)} tables in {TARGET}, {size:.1f} MB")


if __name__ == "__main__":
    main()
