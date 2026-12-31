# Metric definitions

One name, one definition, used the same way in dbt, Python and Power BI. Money is in US dollars at the monthly average rate of the European Central Bank.

## Sales and spend

| Metric | Definition | Where |
|---|---|---|
| **Net sales** | Gross sales − discounts, from the total row of a shop | `fct_sales_daily.net_sales_usd` |
| **Orders** | From the total row of a shop, each company once | `Orders That Happened` |
| **Ad spend** | Paid media in the nine channels | `fct_channel_daily.spend_usd` |
| **Current week** | Average of the last 52 complete weeks of a shop | `fct_brand_baseline` |
| **Net sales per ad dollar** | Net sales ÷ ad spend. It says nothing about the effect of ads, because it also counts the sales that would have come anyway. | `Net Sales per Ad Dollar` |

## Effect of ads

| Metric | Definition | Where |
|---|---|---|
| **Scale** | Typical weekly spend while the channel is on. Around this level the returns start to fall. | `scale_usd` |
| **Slope** | How strongly sales react: sales follow (1 + spend ÷ scale) ^ slope | `slope` |
| **Switch** | A channel that held at least 10% of the budget falls to 20% of its spend or less, or comes back from there. 4 weeks are compared with the 4 weeks before, and the rest of the budget stayed within a factor of 1.5. | `fct_channel_switch` |
| **Correction** | Effect seen at real switches ÷ effect that the regression expects from the changes of all three channels at the same switches | `mart_switch_ratio.calibration_ratio` |
| **Next dollar return** | Net sales that one more dollar brings today: slope × net sales ÷ (scale + spend) | `marginal_roas` |
| **Break-even** | 1 ÷ gross margin. At 40% an ad dollar has to bring $2.50 of net sales. | `Break-even Return` |
| **Steerable channel** | Search, Shopping or Meta with at least 5% of the budget, in a shop that spends at least 1% of net sales on ads | `is_movable` |

## Plan

| Metric | Definition | Where |
|---|---|---|
| **Budget that changes channel** | Half of the sum of all changes, because every dollar leaves one channel and enters another | `Money Moved` |
| **Extra net sales** | Expected net sales with the plan − today, per week, at the same total spend | `Extra Sales` |
| **95% interval** | The middle 95% of the 500 versions, added up for the shops in the selection | `Extra Sales Low`, `Extra Sales High` |
| **Check on unseen quarters** | Extra net sales of a plan chosen on half of the quarters and scored on the other half, with separate effects for every shop. It uses the same correction, so it is not independent. | `mart_portfolio_gain.unseen_gain_usd` |
| **Extra gross profit** | Extra net sales × margin × 52. The spend does not change, so there is no extra cost. | `Extra Profit per Year` |
| **Profit in the simulator** | Extra net sales × margin − extra spend | `Simulated Profit` |
| **Chance of more profit** | Share of the 500 versions in which the scenario earns more than it costs | `Chance of More Profit` |

## Test

| Metric | Definition | Where |
|---|---|---|
| **Expected drop** | Share of sales that the model credits to Meta. The test looks for the same drop in weekly orders. | `expected_drop` |
| **Smallest drop the test can see** | Found with 80% probability at 5% significance. The spread comes from replays of past weeks. | `minimum_detectable_drop` |
| **Chance to see the effect** | Statistical power: probability that the test finds the expected drop. It is lower if the true drop is smaller. | `power` |
