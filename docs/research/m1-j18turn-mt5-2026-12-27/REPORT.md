# Should J18 take larger positions after a breakout or a spike?

**Keep J18 as the comparison strategy. Neither new rule passed.** T48 reduced historical drawdown, giving up $168.88 of net profit against J18. T120 earned less than T48 and lost $52.35 on the short recorded quote test. A follow-up that reduced position sizes gradually improved T48 on standard-cost candles. It earned less at higher costs and lost more on recorded quotes.

[Interactive dashboard](index.html) · [Original plan](PLAN.md) · [Ten checks](checks.csv) · [Quote audit](quotes/QUOTES.md) · [Jump audit](gaps/GAPS.md) · [Follow-up](FOLLOWUP.md)

## Results from $1,000

Each column uses an offline simulation of the archived MT5 XAUUSD-STDc feed. Figures are US dollars after modeled spread, slippage and fees. The full M1 account covers 231 sessions from February 2 through December 22, 2026. The July 1 restart covers the last 125 sessions and starts again at $1,000. The quote test starts again on December 4. These samples overlap.

| Strategy | Full net | Max equity drawdown | Full net at higher costs | July restart | Recorded quote net | Loss on 2% jump |
|---|---:|---:|---:|---:|---:|---:|
| J18 fixed 4× | +$621.94 | 7.03% | +$400.49 | +$189.77 | −$9.62 | 8.10% |
| C04 cuts only | +$300.53 | 7.33% | +$247.56 | +$78.20 | −$6.27 | 8.10% |
| **T48 up to 4.8×** | **+$453.07** | **6.13%** | **+$290.24** | **+$87.15** | **−$8.96** | **9.74%** |
| T120 up to 12× | +$371.29 | 9.50% | +$397.86 | +$156.33 | −$52.35 | 24.42% |
| F48 fixed 4.8× | +$729.64 | 8.38% | +$375.80 | +$187.41 | −$11.70 | 9.79% |
| F120 fixed 12× | +$2,424.68 | 11.57% | +$916.46 | +$894.34 | −$21.77 | 24.43% |
| A120 earlier adaptive | +$1,027.80 | 8.87% | +$552.93 | +$141.23 | −$45.56 | 24.76% |

All columns except higher-cost net use standard costs. The final column is the largest modeled immediate loss on an adverse 2% jump at the observed holdings. It uses equity just before the jump. The maximum drawdown column measures the worst percentage fall from a prior equity peak during the historical replay, following [MetaTrader's relative equity drawdown definition](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report).

T48 made 355 trades, 115 buys and 240 sells, averaging 1.54 per eligible session. It used at most three concurrent positions. The 4.8× limit applied on 80 fills. Actual exposure exceeded 4× on 76. T120 exceeded 4× on only 37 of its 358 fills. Losses triggered smaller subsequent orders, leaving 225 T120 fills at the reduced limit compared with 102 for T48.

[All account results](history.csv) · [Trades](trades.csv) · [Stop changes](stops.csv) · [Matched entries](matched.csv) · [Profit by group](contributions.csv)

## What worked and what failed

Both new strategies use the J18 trading signals and exits. They start with a 4× gross position limit and cut it to 2× during drawdown, when trading costs are large relative to volatility, or when rapid moves trigger protection. C04 makes those cuts without ever raising the limit. All three use 1:500 modeled leverage. The multiple caps the total position value relative to the lower of balance and equity when placing an order. Planned maximum risk is 3.5% on one order and 4% combined and daily. Stops can fill past those budgets.

We ranked twelve combinations on 80 sessions in 2025 and 106 in early 2026. W07 and W08 tied on every ranking metric. The preset tie-break selected W07, which beat C04 at both costs in just 7 of 18 block and maximum-size comparisons. The selected rule requires sufficient volatility relative to costs, a directional candle closing at least 60% through the last three minutes’ range and either an M5-confirmed breakout or confirmation after a spike. A reversal alone cannot trigger a larger order.

- **T48 passed 6 of 10 checks.** It reduced full-period drawdown, beat C04 on July net, had positive rolling medians, stayed within the jump test limit, beat the randomized medians and met the development requirements. It failed full net against J18, profitability on quotes, positive medians in every simulated condition and a majority of paired wins over C04 across designs and cost levels.
- **T120 passed only the development check.** The 2% shock loss exceeded the 10% threshold. At higher costs its July net fell to $26.42 versus $50.80 for C04.
- **The gains from increasing size did not cover the cost of cutting it.** From J18 to C04, full net fell $321.41. Allowing larger orders restored $152.53 for T48 or $70.76 for T120. With T48, only $62.97 of its improvement came from 70 directly matched breakout trades. One matched spike trade lost an extra $1.27. The other $90.84 came from changes in other sizes and which trades occurred.

[Development replays](development.csv) · [Ranking](selection.csv) · [Recorded order details](quotes/exposure.csv)

## Did the timing add value?

We replayed July onward with 100 randomized schedules per cap and cost. Each minute used the same random draw for both caps. We estimated the chance of a raise on eligible opportunities using C04 development fills only, 43/120 at standard costs and 18/69 at higher costs. Each replay retained the protections. The number of qualifying orders, total exposure and subsequent trades could change.

| Strategy | Costs | Actual net | Random median | Difference | Schedules beaten |
|---|---|---:|---:|---:|---:|
| T48 | Standard | +$87.15 | +$82.45 | +$4.70 | 69/100 |
| T48 | Higher | +$50.85 | +$49.25 | +$1.60 | 67/100 |
| T120 | Standard | +$156.33 | +$95.22 | +$61.11 | 83/100 |
| T120 | Higher | +$26.42 | +$31.18 | −$4.76 | 39/100 |

T48's timing benefit was small. The higher-cost July result exceeded C04 by just $0.045 before rounding. T120's apparent timing benefit reversed at higher costs. These comparisons reuse the same prices and cannot provide an independent probability of success.

[Schedule summaries](timing.csv) · [All randomized accounts](random.csv)

## One to two months

We restarted each account on 84 dates for 42 sessions each. Adjacent samples share 41 sessions, and there are only two disjoint windows. A profitable full window can include a losing month.

| Model | Positive at standard costs | Both 21-session halves positive | Median net | Positive at higher costs | Higher-cost median |
|---|---:|---:|---:|---:|---:|
| J18 | 71/84 | 53/84 | +$23.36 | 37/84 | −$9.01 |
| C04 | 46/84 | 31/84 | +$20.40 | 43/84 | +$2.13 |
| T48 | 51/84 | 29/84 | +$20.12 | 42/84 | +$7.32 |
| T120 | 52/84 | 28/84 | +$22.93 | 36/84 | −$5.03 |
| F120 | 84/84 | 80/84 | +$235.67 | 84/84 | +$128.47 |

We also tested 576 price histories under 12 conditions. The first design uses 32 draws of short blocks per condition. The second uses 16 pairs of 21-session blocks from July onward per condition. These are transformations of the same archived changes, so the number of runs does not establish a future success rate.

| Model | Short-block median | Positive / 384 | Long-block median | Positive / 192 | Higher-cost medians, short and long |
|---|---:|---:|---:|---:|---:|
| J18 | +$6.06 | 204 | +$0.23 | 96 | −$6.61 and −$14.32 |
| C04 | −$5.60 | 181 | −$5.37 | 88 | −$14.01 and −$19.39 |
| T48 | −$4.08 | 181 | −$8.77 | 89 | −$15.91 and −$16.80 |
| T120 | −$9.89 | 167 | −$15.99 | 81 | −$19.73 and −$20.09 |
| F120 | +$2.08 | 195 | +$33.30 | 115 | −$40.45 and −$14.93 |

T48 had a positive median at both cost levels in only 2 of 12 short-block conditions and 5 of 12 longer-block conditions. It did well with rapid back-and-forth moves. The standard-cost long-block median was +$58.35 in that condition versus −$31.05 in quiet ranges. Even F120, profitable on every historical restart, had a worst drawdown of 32.76% on the standard-cost short-block paths.

**None of the 8,064 primary simulated accounts or 1,176 historical restarts reached $2,000 with positions closed, let alone $4,000.** The highest such balance in the primary simulations was $1,920.74. The results do not support targeting four times capital in this time frame.

[Restarts](windows.csv) · [Restart summary](window-summary.csv) · [Paired comparisons](paired.csv) · [Price sources](prices.csv) · [All simulated accounts](results.csv) · [Condition summary](summary.csv) · [Coverage](coverage.csv)

## Execution and next decision

Candle tests assume one ounce per lot in 0.01-lot steps. Standard spread, adverse adjustment per fill and round-trip fee were $0.22, $0.10 and $0.07 per ounce. Higher costs used $0.32, $0.20 and $0.14. The separate quote replay used the recorded bid and ask with both slippage and fee settings. The main delay was 150 ms for checks plus 250 ms in transit. We also tested 64 variable schedules. Changes between submission and execution are a reason to test delays, as described in [MetaTrader's testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing). The simulations here use the project's Python engine.

On 6,416,280 quotes from 15 sessions through December 24, all seven strategies lost under main timing at both cost levels. T48 and T120 lost on every variable schedule. T120 increased size four times in the main run, stopped out on all four, then cut size before the one profitable breakout that T48 increased. C04 saved $3.35 over J18, almost entirely on one December 22 trade. The archive is too short to establish execution performance.

Keep the current comparison locked. Its first eligible demo date is December 28, 2026. The offline checkpoint found zero eligible sessions as of December 27. It compares J18, J12D1, G15D4 and K03 after 21 and 42 new sessions. This round added no strategy to that comparison and did not connect to a broker.
