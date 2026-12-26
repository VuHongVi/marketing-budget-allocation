# Where should the next ad dollar go?

[![pipeline](https://github.com/VuHongVi/marketing-budget-allocation/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/marketing-budget-allocation/actions/workflows/ci.yml)

90 online shops spend $1.37M a week on Google, Meta and TikTok ads. This project finds a better split of the same budget for each shop, shows how sure we can be about it, and designs the experiment that should come next.

**SQL and dbt** on DuckDB · **Python** (NumPy, SciPy) · **Power BI** (PBIP, DAX) · **GitHub Actions**

![Decision page of the Power BI report](docs/images/decision.png)

## In 30 seconds

| | |
|---|---|
| **Question** | Which shops should move money between Google Search, Shopping and Meta, and how much? |
| **Answer** | Move $44,400 a week, 3.2% of the budget, in 73 of 90 shops. No channel changes by more than 20%. |
| **Worth** | $46,300 more net sales a week from the same budget, about $2.4M a year. The 95% interval is $10,000 to $95,800 a week. |
| **Surprise** | No simple rule works for everyone. "Move Meta money to Shopping" would lose sales in 40 of 59 shops. |
| **Why believe it** | 188 real moments when a shop switched a channel on or off correct the size of the effects. A separate model also finds a gain, on quarters the plan had never seen. |
| **Next step** | Switch Meta off in the US for one shop for 4 weeks. The chance to see the effect is 93%, and 1% of the media budget is paused. |

## Executive summary

**The problem.** A regression of sales on ad spend says that the next Google Search dollar brings $6.44 of net sales. That is too good to be true. Budgets rise when demand rises, so ads get the credit for sales that would have come anyway. A plan built on such numbers sends money to the wrong place.

**The approach.** A response model estimates what each channel brings in each shop. Then the real switches, where a shop stopped or started one channel while the rest of its budget held still, correct the size of those effects. An exact optimiser splits every budget, and a second model that shares none of the first one's assumptions judges the result.

**The impact.** The correction changes the picture before any money moves. With a 40% gross margin an ad dollar has to bring $2.50 of net sales to pay for itself:

| Net sales from the next dollar, median shop | Regression alone | After the correction | Share of spend where the next dollar does not pay for itself |
|---|---:|---:|---:|
| Google Search | $6.44 | $2.16 | 67% |
| Shopping + Performance Max | $3.91 | $2.49 | 41% |
| Meta | $3.27 | $2.08 | 75% |

![Next dollar before and after the correction](figures/calibration.png)

The plan then finds $46,300 of extra net sales a week, or about $0.96M of gross profit a year (95% interval $0.21M to $1.99M), without spending a dollar more.

### Three recommendations

1. **Approve the plan shop by shop, within ±20%.** Start with the 11 shops that bring 80% of the gain.
2. **Drop the company-wide rules.** Neither "even out Meta and Shopping" nor "move Meta to Shopping" clearly beats doing nothing.
3. **Test Meta before raising it further.** Pause it in the US for Apparel 03 for 4 weeks, with the decision rule agreed before the start.

The [executive report](docs/executive_report.md) has the case on two pages.

## Architecture and data pipeline

```text
  Conjura MMM data set                    ECB and World Bank
  132,759 daily rows, 2019 to 2024       monthly exchange rates
          |                                        |
          v                                        v
+---------------------------------------------------------------------------------+
|  INGESTION   Python     download, check the SHA-256, load every cell as it is   |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  STAGING       dbt      27 channel columns become rows in a single scan         |
|  INTERMEDIATE  dbt      why is a cell empty? which accounts are one company?    |
|  MART          dbt      star schema with enforced contracts, incremental fact   |
+---------------------------------------------------------------------------------+
          |                                                        ^
          v                                                        |  Parquet
+---------------------------------------------------------------------------------+
|  MODEL       Python     estimate > correct on real switches > optimise >        |
|                         judge on unseen quarters > design the next test         |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  DECISION    dbt        plan, gains and 500 versions of every effect: tested    |
+---------------------------------------------------------------------------------+
          |
          v
+---------------------------------------------------------------------------------+
|  POWER BI    PBIP       5 pages, a live budget simulator, a shop drill-through  |
+---------------------------------------------------------------------------------+
```

GitHub Actions runs all of it on every change, from the raw file to the decision tables, with 363 dbt tests and 91 Python tests. It then compares every number with the published ones in [`results/metrics.json`](results/metrics.json).

### The star schema

```mermaid
---
config:
  er:
    nodeSpacing: 24
    rankSpacing: 150
    minEntityHeight: 36
    entityPadding: 10
---
erDiagram
    direction LR
    dim_brand         ||--o{ fct_sales_daily      : "79,878 shop days"
    dim_date          ||--o{ fct_sales_daily      : ""
    dim_brand         ||--o{ fct_channel_daily    : "262,510 shop-channel days"
    dim_date          ||--o{ fct_channel_daily    : ""
    dim_channel       ||--o{ fct_channel_daily    : ""
    dim_brand         ||--o{ fct_geo_sales_daily  : "31,581 shop-country days"
    dim_territory     ||--o{ fct_geo_sales_daily  : ""
    dim_brand         ||--o{ fct_channel_response : "301 effects"
    dim_channel_group ||--o{ fct_channel_response : ""
    dim_brand         ||--o{ fct_budget_plan      : "1,152 plan lines"
    dim_channel_group ||--o{ fct_budget_plan      : ""
```

Totals and countries are separate facts on purpose. The file repeats every sale in a country row, and adding both up counts it twice.

## Key analytical techniques

| Step | The usual way | What this project does, and why |
|---|---|---|
| **What to explain** | The level of weekly sales | The change against the 8 weeks before. Whatever stays the same in a shop, such as its size and its brand, drops out and cannot be mistaken for an ad effect. |
| **Whose effect** | One model per shop, or one for all | Partial pooling. Every shop starts from the average and moves away from it only as far as its own data allow. This beats both the last weeks' average (18% error against 25%) and the seasonal one (24%). |
| **Cause or coincidence?** | Trust the regression | 188 on and off switches in 55 shops as natural experiments. Search keeps 33% of its regression effect, Shopping and Meta 64%. |
| **Does the correction work?** | Hope so | Simulated markets with a known answer. When budgets follow demand fully, the regression is off by a factor of 2.8 and the corrected estimate by 1.13. |
| **Best split** | A generic solver | The problem is concave, so a bisection on the price of the next dollar gives the exact answer in under a millisecond per shop. A test compares it with SciPy's SLSQP. |
| **Is the gain real?** | The optimiser grades its own homework | A judge with one plain regression per shop scores the plan on quarters it never saw: +$103,000 a week. The lower number of the two is the headline. |
| **How sure?** | A standard error | 500 bootstrap versions of the effects, resampling quarters for the regression and shops for the switches. All 500 go into Power BI. |

![Check on simulated markets](figures/simulation_check.png)

SQL choices such as the single-scan unpivot, the incremental model and sorted files are measured in [docs/performance.md](docs/performance.md).

## The dashboard

Each page answers one question, and its headline is a sentence with live numbers. Move a slider or set a filter, and the conclusion rewrites itself.

### Simulator: what if we change a channel ourselves?

![Simulator page](docs/images/simulator.png)

The response curve runs inside DAX, so every slider position is computed for each shop and then added up:

```dax
-- Search, Shopping and Meta hold the values of the sliders
Simulated Extra Sales =
SUMX (
    VALUES ( Business[brand_key] ),
    VAR NetSales = CALCULATE ( SUM ( Baseline[weekly_net_sales_usd] ) )
    VAR Exponent =
        CALCULATE (
            SUMX (
                Response,
                VAR Change =
                    SWITCH (
                        Response[channel_group_key],
                        "search", Search, "shopping_pmax", Shopping, "meta", Meta, 0
                    )
                VAR Pressure = Response[scale_usd] + Response[weekly_spend_usd]
                RETURN
                    Response[slope]
                        * LN ( 1 + DIVIDE ( Response[weekly_spend_usd] * Change, Pressure ) )
            ),
            Response[is_movable] = TRUE ()
        )
    RETURN
        NetSales * ( EXP ( Exponent ) - 1 )
)
```

The insight in the picture: cutting Meta by 20% everywhere helps 40 shops and hurts 27, and profit rises in only 66% of the model versions. That is too uncertain to act on, which is why the plan goes shop by shop.

### Decision: an honest interval for any selection

Intervals cannot be added up. A total made of 90 lower bounds would be far too pessimistic. So the report holds 500 versions of the gain of every shop, adds them up version by version, and reads the interval from the sums. It works for one shop, a category or all of them:

```dax
Extra Sales Low =
VAR Cap = [Selected Cap]
RETURN
    CALCULATE (
        PERCENTILEX.INC (
            VALUES ( 'Plan Gain Draw'[draw_number] ),
            CALCULATE ( SUM ( 'Plan Gain Draw'[gain_usd] ) ),
            0.025
        ),
        'Shift Cap'[shift_cap_key] = Cap
    )
```

A dbt test computes the same interval in SQL and compares it with the one from Python, to the cent.

### Evidence: why believe these numbers?

![Evidence page](docs/images/evidence.png)

Four checks that could each have said no. Net sales run 17% lower while a channel is off. They also dip in the week before the switch, so the effects are read as upper bounds, and the page says so.

### Next test: what should we test first?

![Next test page](docs/images/next_test.png)

The precision of a test is measured, not assumed: the same comparison is replayed on past weeks in which nothing was paused. Only 1 of 9 shops can show the expected drop, so a test in the wrong shop would have been a waste.

### Data quality: can the data be trusted?

![Data quality page](docs/images/data_quality.png)

Adding up the file overstates orders by 53%. The report shows its own test results from the run on GitHub. A right-click on a shop opens its own page ([picture](docs/images/business.png)).

## What this project does not prove

- **A switch is not a randomised experiment.** A shop may stop ads because business is already going badly. That makes the effects upper bounds, and it is the reason for the Meta test.
- **The intervals are wide.** For Shopping and Meta the correction itself runs from about 31% to 116%. The total of the plan is positive in the whole interval, but the largest single gain ($14,100 in Unclassified 10) is not certain.
- **The 40% margin is an assumption.** The file has no costs. A slider changes it.
- **Display, YouTube and TikTok stay as they are.** They are 2% of the budget, too little to measure an effect.
- **One shop was left out of the plan.** Its ads cost 0.4% of net sales, and the model turned that into $109 per ad dollar. Shops below 1% are not steered.

## How to reproduce

Python 3.11 or newer. The download is 37 MB.

```bash
git clone https://github.com/VuHongVi/marketing-budget-allocation.git
cd marketing-budget-allocation
pip install -e ".[dev]"
export DBT_PROJECT_DIR=dbt DBT_PROFILES_DIR=dbt
# in PowerShell: $env:DBT_PROJECT_DIR = "dbt"; $env:DBT_PROFILES_DIR = "dbt"

python ingestion/download.py && python ingestion/load_raw.py
dbt build --exclude decision      # raw to star schema, with every test
python -m budget_allocation       # estimate, optimise, judge, results/metrics.json
dbt build --select decision       # model output to decision tables, with every test
```

**The report.** Open `powerbi/BudgetPlan.pbip` in Power BI Desktop and refresh. It reads the tables in `powerbi/data` from this repository over the web. Power BI asks once for access to `raw.githubusercontent.com`: choose *Anonymous* and keep the level it suggests. To use your own build, run `python -m budget_allocation.export` and set the parameter `DataFolder` to your local folder, with a backslash at the end.

## Repository

| Folder | What is in it |
|---|---|
| `ingestion/` | Download with hash check, load into DuckDB, exchange rates |
| `dbt/` | 34 models in four layers, seeds, 363 tests, exposures |
| `src/budget_allocation/` | Response model, natural experiments, optimiser, judge, geo-test design |
| `powerbi/` | Report and semantic model as text (PBIP), and the tables they read |
| `docs/` | [Executive report](docs/executive_report.md) · [Decision log](docs/decision_log.md) · [Data quality](docs/data_quality.md) · [Metric definitions](docs/metric_definitions.md) · [Performance](docs/performance.md) |
| `tests/`, `ci/`, `benchmarks/` | Python tests, checks on published numbers, measurements |

## Data

Anderson, A. (2024), *Multi-Region Marketing Mix Modeling (MMM) Dataset for Several eCommerce Brands*, figshare, [doi.org/10.6084/m9.figshare.25314841](https://doi.org/10.6084/m9.figshare.25314841), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tables in `powerbi/data` are derived from it. The shops are anonymous in the source. Names such as *Apparel 03* are made up from their category.
