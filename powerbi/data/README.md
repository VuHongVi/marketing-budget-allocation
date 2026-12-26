# Tables for the Power BI report

`python -m budget_allocation.export` writes these Parquet files: the dbt tables that the report [`BudgetPlan.pbip`](../BudgetPlan.pbip) reads, and the results of the dbt tests.

Please keep this page. When the report reads over the web, Power BI tests the address of this page first and finds the tables next to it.
