# Budget plan: executive report

*For the head of marketing and finance. Data: 90 online shops, the last 52 weeks of each. Amounts are US dollars per week unless stated.*

## The decision

**Approve a budget change inside 73 of the 90 shops.** It moves $44,400 a week between Google Search, Shopping and Meta, which is 3.2% of the budget. No shop spends more than today, and no channel changes by more than 20%.

| | Expected | 95% interval |
|---|---:|---:|
| Extra net sales a week | $46,300 | $10,000 to $95,800 |
| Extra net sales a year | $2.4M | $0.5M to $5.0M |
| Extra gross profit a year, at a 40% margin | $0.96M | $0.21M to $1.99M |

![What each option is worth](../figures/plan_value.png)

## Key findings

**1. The usual analysis overstates ads by a factor of 1.6 to 3.** A regression says the next Search dollar brings $6.44 of net sales. In 188 cases a shop really switched a channel on or off, and there sales moved much less. After the correction the figure is $2.16. Break-even is $2.50.

**2. A good part of the budget does not pay for its last dollar.** That is true for 67% of Search spend, 41% of Shopping spend and 75% of Meta spend. It is about the last dollar, not the first one: switching a channel off completely costs about 17% of net sales.

**3. There is no rule that fits every shop.** Meta should grow in 32 shops and shrink in 27. "Move Meta money to Shopping" would lose sales in 40 of 59 shops. A shop-by-shop plan is the only option that clearly beats today.

**4. The gain is concentrated.** 11 shops bring 80% of it. The largest single step is Unclassified 10: $4,600 a week from Shopping to Meta for $14,100 of expected net sales. That estimate alone is uncertain (−$16,900 to $44,800), so it needs watching.

**5. The reports count orders twice.** Adding up the file gives 16.5 million orders, and 10.8 million happened. Country rows repeat the total of a shop, and one company reports through several accounts.

## Three recommendations

| | What | Who decides | Worth | How we will know |
|---|---|---|---|---|
| **1** | Roll out the plan within ±20%, the 11 largest shops first | Head of marketing | $37,400 of the $46,300 a week | Net sales of the changed shops against the unchanged ones after 8 weeks |
| **2** | Stop company-wide channel targets | Head of marketing | Avoids an expected loss of about $31,000 a week from "Meta to Shopping" | Budgets are set per shop |
| **3** | Pause Meta in the US for Apparel 03 for 4 weeks | Head of marketing with finance | Settles whether Meta deserves its $649,000 a week | See the rule below |

**The rule for the test, agreed before it starts.** Meta stays on in the UK, which shows what would have happened anyway. The model expects a drop of 30% in the US. The test can see any drop above 25%.

- *Sales fall by about 30%:* Meta works as expected. Roll out the plan.
- *Sales fall clearly less:* scale the Meta effect down and solve the plan again.
- *No visible drop:* stop the Meta increases and test Shopping next.

The test pauses $14,400 of Meta spend a week and puts $54,300 of net sales a week at risk, 0.5% of the total.

## Risks and how we handle them

| Risk | What we know | What we do |
|---|---|---|
| Shops switched ads off because business was bad | Sales already dip by 6% in the week before a switch. The effects are upper bounds. | Move money between channels, which depends less on the size of the effects. Run the test. |
| The gain is smaller than expected | The interval is wide and stays above zero. A second model finds $103,000 a week on quarters the plan had not seen, positive in 56% of the shops. | Start with 11 shops and a limit of 20%. At a limit of 10% the plan still brings $25,800. |
| The margin is not 40% | The split does not depend on it. The break-even does. | Finance confirms the margin. The simulator has a slider for it. |
| Some costs are missing in the data | 672 daily records show clicks and no spend. | Fix the connection of these ad accounts. |

## What we do not recommend

- **A cut of Meta everywhere.** 20% less would raise profit in only 66% of the model versions, and it hurts 27 shops.
- **More Shopping everywhere.** It looks attractive, but a large part of the upside comes from one shop (Other verticals 02). That is an idea for a test, not a plan.
