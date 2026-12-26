"""Read the dbt mart the model needs and write the model output that dbt tests afterwards."""

from __future__ import annotations

import duckdb
import pandas as pd

from .config import DATABASE, MODEL_OUTPUT


def read_table(name: str, order_by: str) -> pd.DataFrame:
    """Load one mart table in a fixed row order, so that seeded runs are repeatable."""
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        return connection.execute(f"select * from marts.{name} order by {order_by}").df()


def write_output(name: str, frame: pd.DataFrame) -> None:
    """Save one model output as Parquet. dbt reads it as the source `model_output.<name>`."""
    MODEL_OUTPUT.mkdir(parents=True, exist_ok=True)
    target = (MODEL_OUTPUT / f"{name}.parquet").as_posix()
    with duckdb.connect() as connection:
        connection.register("frame", frame)
        connection.execute(f"copy (select * from frame) to '{target}' (format parquet)")
