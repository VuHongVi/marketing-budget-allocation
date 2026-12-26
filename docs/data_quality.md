# Data quality

The source is one file with 132,759 daily rows and 51 columns: 93 accounts, 18 countries, 14 currencies, from July 2019 to June 2024. Adding up the `orders` column gives 16.5 million. 10.8 million orders happened, so the plain sum is 53% too high.

![From the plain sum to the orders that happened](../figures/order_reconciliation.png)

## What was found and what was done

| # | Issue | How it was found | Size | Rule | Guarded by |
|---|---|---|---:|---|---|
| 1 | Country rows repeat the total of the business | On every shop day the countries add up to no more than the row "All Territories" | 48,727 daily rows, 3.9M orders | A fact table of their own, never added to the total | `assert_country_rows_never_exceed_rollup` |
| 2 | One company reports through four accounts | In shared countries the accounts show the same number of orders on 93% to 99% of the days | 3 accounts, 1.9M orders | The account that covers most countries stays | `assert_no_duplicate_businesses_in_dim_brand` |
| 3 | Spend is empty because the channel was not in use | Before the first or after the last day with spend, or no spend ever | 402,440 cells | True zero | unit test `classifies_every_empty_spend_cell` |
| 4 | Spend is empty between two active days | Inside the active period | 53,482 cells | Read as a pause and compared with clicks | unit test `classifies_every_empty_spend_cell` |
| 5 | Clicks without spend | Clicks above zero while spend is empty | 672 cells | Stays as delivered. The build fails when the number grows. | `assert_tracking_gaps_do_not_grow` |
| 6 | Spend without clicks | The reverse | 10,726 cells | Spend is used. Clicks are not part of the model. | `assert_spend_reconciles_raw_to_fact` |

The second issue cannot be seen in the totals, because every account covers another set of countries. [`int_brand_overlap`](../dbt/models/intermediate/int_brand_overlap.sql) compares each pair of accounts country by country and day by day.

## A mistake that became a test

During development 6,952 country rows disappeared. The table of exchange rates had no entry for some of the currencies, and an inner join dropped these rows without a word. Two things came out of it: the rates are complete, and `assert_no_rows_lost_between_staging_and_facts` counts the rows on both sides of every join to the facts.

## The tests

363 dbt tests run on GitHub on every change: 329 on columns, 24 on tables, 7 business rules and 3 unit tests. Beyond the usual keys and ranges:

| Test | What it protects |
|---|---|
| `assert_spend_reconciles_raw_to_fact` | Not a dollar of spend is lost between the raw file and the fact table |
| `assert_brand_calendars_have_no_gaps` | The model compares each week with the 8 before it, so a missing week would shift everything |
| `assert_sql_and_python_agree_on_the_interval` | The interval in Power BI and the one in Python are the same number, to the cent |

Every mart has an enforced contract. A renamed column or a changed type stops the build there and never reaches the report.

## For the people who own the source

1. **Reconnect the ad accounts with clicks and no spend.** 672 daily costs are missing.
2. **Mark accounts that belong to the same company.** The duplicates were found by comparing orders, and a flag would have been enough.
3. **Deliver totals and countries as two files.** The current layout invites everyone to count twice.
