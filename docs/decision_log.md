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
| **Correct the size of the effects on real switches** | Use the regression as it is | Budgets follow demand, so the regression is too optimistic. On simulated markets it was off by 2.8 times, and the correction brought that to 1.13. The simulated switches come at random times. If real shops stop ads because sales are falling, the corrected effects are still too large. |
| **A switch**: the channel falls to 20% or less (or rises from there), held at least 10% of the budget, and the rest stayed within a factor of 1.5 | Stricter or looser limits | Windows of 3 and 6 weeks and a factor of 1.3 for the rest give a ratio of 0.19 to 0.53 for Search, 0.41 to 0.71 for Shopping and 0.41 to 0.64 for Meta. For Shopping and Meta the 20% matters more, see the table below. The conclusion "less than the regression" holds for all of them, the exact size does not. |
| **The other channels count at a switch** | Use only switches where they stand still | The rest of the budget changed by more than 10% in 117 of the 188 switches and by more than 20% in 67, by 15% in the median case. So the expected effect adds up the real changes of Search, Shopping and Meta. This assumes that the regression is too high by the same factor for the channels that moved along. |
| **The three ratios borrow strength** (random effects) | Each channel on its own | Each has only 46 to 77 switches. On their own the ratios are 0.29, 0.76 and 0.73. |

What a stricter "off" changes. The ratios and the next dollar in the median shop are for Search / Shopping / Meta. The next section explains the targeted cut.

| Spend left when off | Up to 20% (used) | Up to 10% | Up to 5% |
|---|---:|---:|---:|
| Switches (shops) | 188 (55) | 111 (45) | 95 (40) |
| Ratio | 0.33 / 0.64 / 0.64 | 0.26 / 0.34 / 0.35 | 0.24 / 0.24 / 0.24 |
| Next dollar | $2.16 / $2.49 / $2.08 | $1.60 / $1.38 / $1.15 | $1.49 / $0.96 / $0.79 |
| Plan: extra net sales a week | $46,300 | $28,900 | $25,900 |
| 95% interval | $10,000 to $95,800 | $5,700 to $80,000 | −$21,100 to $85,200 |
| Targeted cut: extra gross profit a week | $63,700 | $119,300 | $147,200 |
| 95% interval | $7,400 to $103,400 | −$19,300 to $162,800 | −$52,700 to $206,000 |

Only 56 of the 188 switches are complete stops or restarts. All seven limits point to a gain, between $25,900 and $58,300 a week. The interval stays above zero for three of them and includes zero for the other four. The intervals cover chance, not the choice of a limit, so every limit that was tried is listed:

| Spend left when off | Switches (shops) | Next Meta dollar, median shop | Extra net sales a week | 95% interval |
|---|---:|---:|---:|---:|
| Up to 5% | 95 (40) | $0.79 | $25,900 | −$21,100 to $85,200 |
| Up to 10% | 111 (45) | $1.15 | $28,900 | $5,700 to $80,000 |
| Up to 15% | 151 (53) | $1.31 | $34,200 | $7,800 to $68,400 |
| Up to 20% (used here) | 188 (55) | $2.08 | $46,300 | $10,000 to $95,800 |
| Up to 25% | 237 (64) | $2.16 | $58,300 | −$9,700 to $95,800 |
| Up to 30% | 294 (70) | $2.32 | $38,800 | −$16,200 to $76,200 |
| Up to 40% | 482 (80) | $2.51 | $45,900 | −$4,700 to $83,200 |

## The plan

| Decision | Alternatives | Why |
|---|---|---|
| **The total of every shop stays the same** | Move money between shops, or cut 20% where the next dollar is below break-even | Shops are separate companies. The targeted cut takes $157,500 a week out of the budget and is expected to earn more in the short run: $63,700 of gross profit a week against $18,500 for the plan. It is ahead in 90% of the model versions, and on unseen quarters it brings $54,900 against $41,200. But its value depends on the full size of the effects, the least certain number here. If all effects are too high by the same factor, the best split stays the same and only its worth shrinks. So the Meta test comes before any cut. |
| **A first round in 11 shops** | All 73 at once | They bring just over 80% of the expected gain: $37,400 a week ($400 to $80,500). Only 1 of the 73 shops has an interval above zero on its own. The 8-week comparison was replayed on 50 past windows, and these shops usually drift by 10% against the others. The plan should add 0.8%, so the round cannot confirm the gain, and only a fall of about 24% would stand out. The Meta test is the real measurement. |
| **No rule for all shops** | "Even out Meta and Shopping", "Move Meta to Shopping" | The intervals of both include zero. For "Meta to Shopping" the model expects a loss of $31,200 a week in total and a loss in 40 of 59 shops. The check on unseen quarters agrees on the total (−$57,100), but sees a loss in only 22 of the 59. |
| **No channel changes by more than 20%** | 5% to 30%, all in the report | The effects come from budgets near today's. Far away from there the curve is a guess. |
| **A channel below 5% of the budget stays as it is** | Steer every channel | Too small to see an effect. |
| **A shop whose ads cost less than 1% of net sales is left out** | Keep it | One shop spends 0.4%, the next lowest 2.5%. Effects are percentages of sales, so the model gave that shop $109 per ad dollar and 8% of the whole gain. The plan fell from $50,500 to $46,300 a week when it was taken out. |
| **An exact optimiser** (bisection) | SciPy's general solver | Same answer, tested against it, and fast enough to solve every shop for six limits. |
| **A check on unseen quarters** | Report the gain that the optimiser promises | An optimiser always looks good on the estimates it optimised. The check estimates the ad effects of every shop on its own, on the half of the quarters that the plan did not use. It is not independent: the response curves are the same, and so is the correction, which comes from all quarters. It finds $103,000 a week ($29,800 to $117,100), is negative in 32 of 73 shops, and 71% of the total comes from Unclassified 10. Without that shop it finds $29,700 (−$10,100 to $51,000). These intervals leave out the uncertainty of the correction. |
| **The headline is the model's $46,300** | The $103,000 of the check | Separate effects per shop are noisy, and most of that total is one shop. The check points to a gain. It does not prove one or measure its size. |

## The next test

| Decision | Alternatives | Why |
|---|---|---|
| **A country holdout inside one shop** | An A/B test on users | A user test needs tracking across devices, and the ad platform runs and counts it. A country test is read from the shop's own orders. Two countries of one shop share the brand, the products and most of the season. |
| **Meta first** | Search or Shopping first | It holds 47% of the money, and the plan raises it. |
| **The precision is measured by replaying the past** | A textbook formula | Weekly sales are not independent. 89 replays without a pause show how large a difference appears by chance. |
| **4 weeks** | 2, 6 or 8 weeks | If sales fall by the expected 30%, 2 weeks show it with a chance of 88%, 4 weeks 93%, 8 weeks 97%. Four more weeks would put another $217,000 of net sales at risk for 4 points of certainty. A smaller drop is harder to see: with 4 weeks the chance is 58% for 20%, about where Meta only just pays for itself, and 43% for 17%, the average drop at the switches. |

## Technology

| Decision | Alternatives | Why |
|---|---|---|
| **DuckDB and dbt** | A cloud warehouse | The pipeline runs on GitHub and on a laptop without an account. The SQL is close to BigQuery and Snowflake, see [performance.md](performance.md). |
| **500 versions of every effect in Power BI** | Fixed intervals from Python | The reader can filter and move sliders, and the interval stays right. It takes 315,000 extra rows, which is small for Power BI. |
| **PBIP instead of PBIX** | One binary file | The model and the pages are text, so a change can be reviewed line by line. |
