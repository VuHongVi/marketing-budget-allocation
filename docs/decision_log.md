# Decision log

Every choice that moves a number, what else was possible, and what the data said. The values live in [`config.py`](../src/budget_allocation/config.py) and [`dbt_project.yml`](../dbt/dbt_project.yml).

## Data

| Decision | Alternatives | Why |
|---|---|---|
| **Totals and countries are separate fact tables** | One table with a territory column | The total of a shop is repeated in its country rows. In one table every sum would be wrong unless the reader remembers a filter. A test proves on every shop day that the countries never exceed the total. |
| **Four accounts of one company count once** | Trust the 93 ids | In a shared country they show the same number of orders on 93% to 99% of the days. The account that covers most countries stays and three go, so 90 shops are left. |
| **An empty spend cell gets a reason before it becomes zero** | `coalesce(spend, 0)` | "Never used", "outside the active period" and "paused" are true zeros. A cell with clicks and no spend is a lost record. Those are counted and guarded by a test. |
| **Monthly exchange rates** from the ECB, the World Bank for the Chilean peso | Daily rates | Budgets are planned by month. The rates are a committed seed, so the pipeline does not depend on a web service. |
| **Performance Max counts as Shopping** | A channel of its own | Shops moved their Shopping campaigns there: its share of the group went from 3% in early 2022 to 78% in early 2023. As its own channel, the move would look like a Shopping stop and a new channel. |

## The response model

| Decision | Alternatives | Why |
|---|---|---|
| **Explain changes against the 8 weeks before** | Explain the level of sales | In levels a shop that is large spends a lot and sells a lot, and the model calls that an effect. Changes remove everything constant. |
| **Diminishing returns** (logarithm) **and carry-over** into the next weeks | Straight line, no carry-over | A straight line would put the whole budget into one channel. The carry-over rates are assumed (10% for Search and Shopping, 30% for Meta). 27 other combinations were tried: the same channel leads in all of them, and the error moves only between 0.319 and 0.327. |
| **Partial pooling**, strength tuned on three windows before the holdout | One model for all, or one per shop | On 720 unseen shop weeks the typical error is 18.0%, against 18.3% for one model for all and 24.7% for the average of the last weeks. The gain in accuracy over one model for all is small. The reason to keep the differences is that they come back: the ones found in half of the quarters also show up in the other half (slope 1.35 [1.03 to 1.79] and 1.21 [0.85 to 1.74], where 1 is a perfect match and 0 is noise). |
| **Correct the size of the effects on real switches** | Use the regression as it is | Budgets follow demand, so the regression is too optimistic. On simulated markets it was off by 2.8 times, and the correction brought that to 1.13. |
| **A switch**: the channel falls to 20% or less (or rises from there), held at least 10% of the budget, and the rest stayed within a factor of 1.5 | Stricter or looser limits | Other limits give a ratio of 0.19 to 0.53 for Search, 0.41 to 0.71 for Shopping and 0.41 to 0.64 for Meta. The conclusion "less than the regression" holds for all of them, the exact size does not. |
| **The three ratios borrow strength** (random effects) | Each channel on its own | Each has only 46 to 77 switches. On their own the ratios are 0.29, 0.76 and 0.73. |

## The plan

| Decision | Alternatives | Why |
|---|---|---|
| **The total of every shop stays the same** | Move money between shops, or change the total | Shops are separate companies. And moving money between channels depends on the difference between effects, which is known better than their absolute size. |
| **No channel changes by more than 20%** | 5% to 30%, all in the report | The effects come from budgets near today's. Far away from there the curve is a guess. |
| **A channel below 5% of the budget stays as it is** | Steer every channel | Too small to see an effect. |
| **A shop whose ads cost less than 1% of net sales is left out** | Keep it | One shop spends 0.4%, the next lowest 2.5%. Effects are percentages of sales, so the model gave that shop $109 per ad dollar and 8% of the whole gain. The plan fell from $50,500 to $46,300 a week when it was taken out. |
| **An exact optimiser** (bisection) | SciPy's general solver | Same answer, tested against it, and fast enough to solve every shop for six limits. |
| **An independent judge** on unseen quarters | Report the gain that the optimiser promises | An optimiser always looks good on the estimates it optimised. The judge shares neither the data nor the pooling. |
| **The headline is the lower of the two numbers** | The judge's $103,000 | One regression per shop is noisy. It answers whether there is a gain, not how large it is. |

## The next test

| Decision | Alternatives | Why |
|---|---|---|
| **A country holdout inside one shop** | An A/B test on users | A user test needs tracking across devices, and the ad platform runs and counts it. A country test is read from the shop's own orders. Two countries of one shop share the brand, the products and most of the season. |
| **Meta first** | Search or Shopping first | It holds 47% of the money, and the plan raises it. |
| **The precision is measured by replaying the past** | A textbook formula | Weekly sales are not independent. 89 replays without a pause show how large a difference appears by chance. |
| **4 weeks** | 2, 6 or 8 weeks | 2 weeks give 88%, 4 weeks 93%, 8 weeks 97%. Four more weeks would put another $217,000 of net sales at risk for 4 points of certainty. |

## Technology

| Decision | Alternatives | Why |
|---|---|---|
| **DuckDB and dbt** | A cloud warehouse | The pipeline runs on GitHub and on a laptop without an account. The SQL is close to BigQuery and Snowflake, see [performance.md](performance.md). |
| **500 versions of every effect in Power BI** | Fixed intervals from Python | The reader can filter and move sliders, and the interval stays right. It takes 315,000 extra rows, which is small for Power BI. |
| **PBIP instead of PBIX** | One binary file | The model and the pages are text, so a change can be reviewed line by line. |
