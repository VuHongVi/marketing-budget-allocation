# Where should the next ad dollar go?

[![pipeline](https://github.com/VuHongVi/marketing-budget-allocation/actions/workflows/ci.yml/badge.svg)](https://github.com/VuHongVi/marketing-budget-allocation/actions/workflows/ci.yml)

90 online shops spend $1.37M a week on Google, Meta and TikTok ads. This project proposes a better split of the same budget for each shop, shows how sure we can be about it, and designs the experiment that should come next.

**SQL and dbt** on DuckDB · **Python** (NumPy, SciPy) · **Power BI** (PBIP, DAX) · **GitHub Actions**

![Decision page of the Power BI report](docs/images/decision.png)

## In 30 seconds

| | |
|---|---|
| **Question** | Which shops should move money between Google Search, Shopping and Meta, and how much? |
| **Answer** | Move $44,400 a week, 3.2% of the budget, in 73 of 90 shops. No channel changes by more than 20%. Run it in 11 shops first and measure. |
| **Worth** | $46,300 more net sales a week from the same budget, about $2.4M a year. The 95% interval is $10,000 to $95,800 a week. Other definitions of a switched-off channel give $25,900 to $58,300, and for four of the seven tried the interval includes zero. |
| **Surprise** | No simple rule works for everyone: in the model, "Move Meta money to Shopping" loses sales in 40 of 59 shops. And on short-run profit, a targeted cut beats this plan. |
| **Why believe it** | 188 real switches correct the size of the effects: a channel fell to 20% of its normal spend or less, or came back from there. A check on quarters the plan had not seen also finds a gain, but 71% of it comes from one shop. |
| **Next step** | Switch Meta off in the US for one shop for 4 weeks (1% of the media budget). The chance to see the effect is 93% for the expected sales drop of 30%, 58% for 20% and 43% for 17%. |

## Executive summary

**The problem.** A regression of sales on ad spend says that the next Google Search dollar brings $6.44 of net sales. That is too good to be true. Budgets rise when demand rises, so ads get the credit for sales that would have come anyway. A plan built on such numbers sends money to the wrong place.

**The approach.** A response model estimates what each channel brings in each shop. Then 188 real switches, where a channel nearly stopped or came back, correct the size of those effects. The rest of the budget often moved too, by 15% in the median case, so the correction counts the changes of all three channels. An exact optimiser splits every budget. A second regression, with separate effects for every shop, checks the plan on quarters it had not seen. It uses the same correction, so it is a check, not an independent proof.

**The impact.** The correction changes the picture before any money moves. With a 40% gross margin an ad dollar has to bring $2.50 of net sales to pay for itself:

| Net sales from the next dollar, median shop | Regression alone | After the correction | Share of spend where the next dollar does not pay for itself |
|---|---:|---:|---:|
| Google Search | $6.44 | $2.16 | 67% |
| Shopping + Performance Max | $3.91 | $2.49 | 41% |
| Meta | $3.27 | $2.08 | 75% |

![Next dollar before and after the correction](figures/calibration.png)

The plan then finds $46,300 of extra net sales a week, or about $0.96M of gross profit a year (95% interval $0.21M to $1.99M), without spending a dollar more. That is 0.4% of net sales, and its size depends on when a channel counts as switched off:

| Spend left when off | Switches (shops) | Next Meta dollar, median shop | Extra net sales a week | 95% interval |
|---|---:|---:|---:|---:|
| Up to 5% | 95 (40) | $0.79 | $25,900 | −$21,100 to $85,200 |
| Up to 10% | 111 (45) | $1.15 | $28,900 | $5,700 to $80,000 |
| Up to 15% | 151 (53) | $1.31 | $34,200 | $7,800 to $68,400 |
| Up to 20% (used here) | 188 (55) | $2.08 | $46,300 | $10,000 to $95,800 |
| Up to 25% | 237 (64) | $2.16 | $58,300 | −$9,700 to $95,800 |
| Up to 30% | 294 (70) | $2.32 | $38,800 | −$16,200 to $76,200 |
| Up to 40% | 482 (80) | $2.51 | $45,900 | −$4,700 to $83,200 |

All seven limits point to a gain, between $25,900 and $58,300 a week. The interval stays above zero for three of them and includes zero for the other four. So the direction is more certain than the size.

### Why not simply spend less?

On short-run profit, a targeted cut beats this plan. It takes 20% out of a channel only where the next dollar does not pay for itself. Changes per week, at a 40% margin:

| | This plan | Cut Meta by 20% in every shop | Targeted cut |
|---|---:|---:|---:|
| Ad spend | $0 | −$129,300 | −$157,500 |
| Net sales | +$46,300 | −$280,700 | −$234,400 |
| Gross profit after ad spend | +$18,500 | +$17,100 | +$63,700 |
| 95% interval of the profit | $4,000 to $38,300 | −$69,000 to $75,300 | $7,400 to $103,400 |

The targeted cut is ahead of the plan in 90% of the model versions, and the check on unseen quarters agrees (+$54,900 against +$41,200). With limits of 10% and 5% its expected profit grows, but the interval includes zero.

The plan answers another question: how to split a budget that stays the same. That split would not change if all effects were half as large. Whether a cut pays depends on exactly that size, and the model can be wrong in both directions. It looks 8 weeks ahead, so it cannot see later sales, new customers who come back, or competitors who take the space. And shops that stop ads in bad times make the effects look too large.

So test Meta first. Then decide on cuts, shop by shop.

### Three recommendations

1. **Run the plan in 11 shops first, within ±20%, and measure.** They bring just over 80% of the expected gain. It is not a sure win: only 1 of the 73 shops has an interval above zero on its own.
2. **Drop the company-wide rules.** Neither "even out Meta and Shopping" nor "move Meta to Shopping" clearly beats doing nothing.
3. **Test Meta before raising it beyond this plan, and before any cut.** Pause it in the US for Apparel 03 for 4 weeks, with the decision rule agreed before the start.

The [executive report](docs/executive_report.md) has the case for decision makers.

## Architecture and data pipeline

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/pipeline_dark.svg">
  <img src="docs/images/pipeline_light.svg" width="100%" alt="Data pipeline. Python checks and loads the raw files. dbt builds staging, intermediate and mart tables in DuckDB. A Python model reads the star schema, estimates the effects, corrects them on 188 real switches, optimises the budget, judges it on unseen quarters and designs the next test. Its results go back to dbt as Parquet, where the decision tables are tested. Power BI shows them on 5 pages. GitHub Actions runs everything up to the decision tables on every change.">
</picture>
</p>

The coloured loop is the part that matters. The model reads the star schema, and its results go back through dbt, so the plan is tested like every other table.

GitHub Actions runs all of it on every change, from the raw file to the decision tables, with 363 dbt tests and 103 Python tests. It then compares every number with the published ones in [`results`](results).

### The star schema

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/star_schema_dark.svg">
  <img src="docs/images/star_schema_light.svg" width="100%" alt="Star schema with 12 fact tables in rows and 7 dimensions in columns. A dot marks each of the 29 keys, and dbt tests every one. Three tables hold what happened: sales per shop and day, sales per shop, country and day, and spend per shop, channel and day. Nine tables hold what the model found, such as switches, effects, the budget plan and its gains. All twelve join to the brand dimension.">
</picture>
</p>

What the model found joins to the same dimensions as what happened, so one page of the report can show the history of a shop and its plan together.

Totals and countries are separate facts on purpose. The file repeats every sale in a country row, and adding both up counts it twice.

## Key analytical techniques

| Step | The usual way | What this project does, and why |
|---|---|---|
| **What to explain** | The level of weekly sales | The change against the 8 weeks before. Whatever stays the same in a shop, such as its size and its brand, drops out and cannot be mistaken for an ad effect. |
| **Whose effect** | One model per shop, or one for all | Partial pooling: a shop moves away from the average only as far as its own data allow. The typical error on unseen weeks is 18.0%, against 24.7% for the average of the last weeks. One model for all shops gets 18.3%, so pooling adds little accuracy. |
| **Cause or coincidence?** | Trust the regression | 188 switches in 55 shops as natural experiments. Only 56 are complete stops or restarts, and in 117 the rest of the budget moved by more than 10%, so all three channels are counted. Search keeps 33% of its regression effect, Shopping and Meta 64%. With the strictest definition all keep 24%. |
| **Does the correction work?** | Hope so | Simulated markets with a known answer. When budgets follow demand fully, the regression is off by a factor of 2.8 and the corrected estimate by 1.13. The simulated switches come at random times, real ones may not. |
| **Best split** | A generic solver | The problem is concave, so a bisection on the price of the next dollar gives the exact answer in under a millisecond per shop. A test compares it with SciPy's SLSQP. |
| **Is the gain real?** | The optimiser grades its own homework | A regression with separate effects for every shop scores the plan on quarters it never saw: +$103,000 a week. It is a check, not an independent proof: it uses the same correction, 71% of its gain comes from one shop, and it is negative in 32 of 73 shops. Without that one shop it finds +$29,700 (95% interval −$10,100 to $51,000). |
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

### Decision: the right interval for any selection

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

Four checks that could each have said no. Net sales run 17% lower while a channel is at 20% of its spend or less. They also dip in the week before the switch, so the effects are read as upper bounds, and the page says so. The check on unseen quarters shares its correction with the plan, so it counts for less.

### Next test: what should we test first?

![Next test page](docs/images/next_test.png)

The precision of a test is measured, not assumed: the same comparison is replayed on past weeks in which nothing was paused. Only 1 of 9 shops can show the expected drop, so a test in the wrong shop would have been a waste. The 93% on the page is the chance for that drop of 30%. For 20%, about where Meta only just pays for itself, it is 58%, and for 17% it is 43%.

### Data quality: can the data be trusted?

![Data quality page](docs/images/data_quality.png)

Adding up the file overstates orders by 53%. The report shows its own test results from the run on GitHub. A right-click on a shop opens its own page ([picture](docs/images/business.png)).

## What this project does not prove

- **A switch is not a randomised experiment.** A shop may stop ads because business is already going badly. That makes the effects upper bounds, and it is the reason for the Meta test.
- **The gain is not certain.** Its interval covers chance, not the choice of definition. With a limit of 5%, 25%, 30% or 40% instead of 20% it includes zero. For Shopping and Meta the correction itself runs from about 31% to 116%. The largest single gain ($14,100 in Unclassified 10) runs from −$16,900 to $44,800.
- **The first round cannot confirm the gain.** The plan should add 0.8% to the sales of the 11 shops, and those drift by about 10% against the other shops within 8 weeks anyway. Only a fall of about 24% would stand out.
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
python -m budget_allocation.robustness   # stricter checks of the result, results/robustness.json
dbt build --select decision       # model output to decision tables, with every test
```

**The report.** Open `powerbi/BudgetPlan.pbip` in Power BI Desktop and refresh. It reads the tables in `powerbi/data` from this repository over the web. Power BI asks once for access to `raw.githubusercontent.com`: choose *Anonymous* and keep the level it suggests. To use your own build, run `python -m budget_allocation.export` and set the parameter `DataFolder` to your local folder, with a backslash at the end.

## Repository

| Folder | What is in it |
|---|---|
| `ingestion/` | Download with hash check, load into DuckDB, exchange rates |
| `dbt/` | 34 models in four layers, seeds, 363 tests, exposures |
| `src/budget_allocation/` | Response model, natural experiments, optimiser, judge, robustness checks, geo-test design |
| `powerbi/` | Report and semantic model as text (PBIP), and the tables they read |
| `docs/` | [Executive report](docs/executive_report.md) · [Decision log](docs/decision_log.md) · [Data quality](docs/data_quality.md) · [Metric definitions](docs/metric_definitions.md) · [Performance](docs/performance.md) |
| `tests/`, `ci/`, `benchmarks/` | Python tests, checks on published numbers, measurements |

## Use of AI

I used AI to write code, tests and text in this project. The questions, the metric definitions and the conclusions are my responsibility. [What the AI got wrong, and how it was caught](docs/ai_corrections.md). Every number can be rebuilt from the raw file.

## Data

Anderson, A. (2024), *Multi-Region Marketing Mix Modeling (MMM) Dataset for Several eCommerce Brands*, figshare, [doi.org/10.6084/m9.figshare.25314841](https://doi.org/10.6084/m9.figshare.25314841), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tables in `powerbi/data` are derived from it. The shops are anonymous in the source. Names such as *Apparel 03* are made up from their category.

## Licence

Code: [MIT](LICENSE). Data: as stated above.
