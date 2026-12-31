# U04 on one-minute gold | Consistency across changing markets

**G15 reduced losses in sharp moves. It did not establish consistent profitability.** At the 3.5% risk ceiling, it lowered the worst loss in the 2% gap test from 108.50% of equity for U04 to 8.09%. Its historical profit fell from $3,564.24 to $333.39. On 768 simulated markets the median G15 account lost $5.91. The strategy lost money across all execution settings on the original 15 recorded sessions.

Keep the four-times position value limit as a research control. Do not deploy G15 or raise risk to make up the missing profit. The best evidence for a change in the next test is to take smaller positions on weaker signals and investigate whether the entry has an edge after costs. That approach also lost money on the actual recorded sequence.

[Interactive results](index.html) · [Plan fixed before evaluation](PLAN.md) · [Pass and fail checks](checks.csv) · [Execution study](quotes/QUOTES.md) · [Jump stress](gaps/GAPS.md)

## Comparing the same $1,000 account

All simulations used archived XAUUSD-STDc MT5 data with 1:500 modeled leverage and included spread, adverse slippage and fees. No broker connection, orders or live settings changes were involved. The main comparison uses a 3.5% ceiling per trade and 4% combined and daily planned risk limits. The ceiling applies to planned loss at the stop. Actual losses can exceed it. Drawdown measures the maximum decline from peak equity including open positions, consistent with the [MT5 relative equity drawdown definition](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report).

| Result | U04 | V04 | G15 |
|---|---:|---:|---:|
| Net over 231 historical sessions | +$3,564.24 | +$409.38 | +$333.39 |
| Maximum equity drawdown | 13.41% | 7.73% | 6.16% |
| Higher-cost historical net | +$2,171.52 | +$401.23 | +$237.43 |
| July restart net over 125 sessions | +$1,507.67 | +$9.32 | +$10.63 |
| Largest gross position at order time | 53.92× | 6.00× | 4.00× |
| Worst loss on a 2% adverse jump | 108.50% | 12.22% | 8.09% |
| Original December quotes, main delay | +$50.91 | −$42.12 | −$34.05 |
| Same quotes, median variable delay | −$23.07 | −$42.44 | −$33.98 |
| Median net on 768 new 42-session simulations | −$38.77 | −$6.40 | −$5.91 |
| Profitable at the end | 315 | 338 | 336 |
| Profitable in both 21-session halves | 170 | 161 | 160 |
| Median / worst simulated drawdown | 17.34% / 42.32% | 5.14% / 14.76% | 3.71% / 8.51% |
| Market types with positive medians at both costs | 2 / 12 | 4 / 12 | 5 / 12 |

The gap test applies an isolated shock at each exposed minute open. A loss over 100% signals potential equity exhaustion before allowing for any broker liquidation. It does not quantify the probability of the shock or predict a broker’s final settlement. G15 had lower equity drawdown than U04 on every paired base-cost price path, and lower drawdown than V04 on 707 of 768. G15 beat V04 on both net and drawdown on 390 paths.

## What we tuned

The 24 combinations tested confirmation requirements, volatility relative to costs, fixed stops and two trailing rules. The ranking favored positive medians across the most market conditions at both cost assumptions, then consistency across the two halves. Twelve candidates met the activity and historical profitability thresholds. Selection used 80 eligible 2025 sessions, 106 February–June 2026 sessions and 192 simulations generated from that early 2026 period. No later source prices or quote results entered this ranking. Earlier research had already used the archive and scenario designs.

G15 earned a profit in 12 of 12 historical development runs. Market types passing both costs declined from 9 of 12 in development to 5 of 12 on the main evaluation. This deterioration is a reason to discount the fit.

- Start with U04’s M1 retest and EMA25 pullback entries. Require bullish completed M5 and M15 candles for buys or bearish M5 and M30 candles for sells.
- Require the average true range (ATR) over 14 completed minutes to cover estimated round-trip costs at least twice. Skip signals if ATR is at least double the earlier 60-minute reference.
- Limit total position value at submission to four times the smaller of balance and equity. Halve that limit and the stop budget when volatility exceeds 1.5 times its reference or falls below three times cost. Halve them again when the sizing basis falls at least 4% below the closed balance peak. Existing positions consume the limit. Lot sizes round down to 0.01.
- Keep the original target, profit pause, loss streak reductions and one-hour expiry. Once a position gains 1.75 times its initial stop distance, trail by two closed ATRs if the stop can tighten and cover exit costs. Keep the submitted quantity unchanged in transit.

[Ranked versions](selection.csv) · [Development accounts](development.csv) · [Early simulations](early-paths.csv) · [Early price identifiers](early-draws.csv)

## How much did the risk ceiling matter?

The historical replay covers February 2 through December 22, 2026. The July restart begins with fresh capital. These samples overlap.

| G15 maximum planned risk | Full net | Max drawdown | Trades | July restart | 2% jump loss | Simulated median | Both halves profitable | Checks passed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2% | +$192.56 | 6.04% | 166 | +$4.36 | 8.08% | −$5.55 | 147 / 768 | 6 / 9 |
| 3.5% | +$333.39 | 6.16% | 162 | +$10.63 | 8.09% | −$5.91 | 160 / 768 | 5 / 9 |
| 4% | +$254.00 | 6.19% | 161 | +$8.54 | 8.18% | −$5.96 | 156 / 768 | 5 / 9 |

The 2% profile also lowers combined and daily limits to 3%. At 3.5%, the position cap constrained 156 of 162 orders. The median position was 0.71 lots. There were 39 buys and 123 sells across 86 active days, averaging 0.70 trades per eligible session. Sells contributed $314.45 and buys $18.95. Modeled trading costs were $65.18, about $0.40 per trade.

Of the 11 months, seven earned money. March alone earned $167.64. From July onward only 38 of 84 rolling 42-session accounts were profitable, with a median loss of $7.40. Adjacent windows share 41 days and only two full non-overlapping periods fit. One of those two was profitable.

[Historical accounts](history.csv) · [Trades](trades.csv) · [Stop changes](stops.csv) · [Months and trade groups](breakdown.csv) · [Rolling summary](window-summary.csv) · [All windows](windows.csv)

## Which conditions still hurt?

The main evaluation uses 64 fresh draws of historical five-session blocks, each transformed into 12 price paths of 42 sessions. Each condition therefore has 64 observations per cost level. We ran U04, V04 and G15 on identical prices. The transformations share source data and receive equal weight. Results measure sensitivity and do not predict the chance of a future gain.

| Gold movement | G15 profitable / 64 | Both halves profitable | Median net | Higher-cost median net |
|---|---:|---:|---:|---:|
| Mixed blocks | 39 | 23 | +$18.20 | +$6.48 |
| Upward pressure | 28 | 19 | −$2.39 | −$3.21 |
| Downward pressure | 37 | 17 | +$7.59 | +$7.58 |
| Rally then decline | 32 | 13 | +$0.29 | +$6.39 |
| Decline then rally | 33 | 13 | +$2.51 | +$0.95 |
| Quiet range | 13 | 2 | −$11.24 | −$2.86 |
| Fast reversals | 10 | 1 | −$16.58 | −$8.37 |
| Alternating volatility | 36 | 21 | +$5.79 | +$11.77 |
| Jump and recoil | 33 | 15 | +$1.07 | −$6.43 |
| Jump and continuation | 33 | 16 | +$1.80 | −$5.50 |
| Quiet then breakout | 25 | 15 | −$10.66 | −$5.78 |
| Random direction | 17 | 5 | −$19.94 | −$18.19 |

At 3.5%, G15 finished positive on 336 of 768 base paths, with no inactive accounts. Gains on a few large winners lifted the average to +$5.49, while the median was −$5.91. At higher costs the median was −$2.96, with 328 profitable and ten inactive. The cost filter rejects more trades under stress. Median activity dropped from 26 trades to 13. No account in the main price simulations doubled or quadrupled $1,000. G15’s best closing balance across all three ceilings and both cost settings was $1,348.14.

In a separate check we created 384 paths from two non-overlapping 21-session blocks per draw taken from July onward. Each segment starts on the corresponding weekday. We used pre-July prices to initialize indicators. The 32 block pairs can reuse days across draws. The longer runs preserve more of the original sequence and use a different source period. Both changes can affect the results.

| Strategy, 3.5% ceiling | Profitable / 384 | Both halves | Median net | Higher-cost median | Worst base drawdown |
|---|---:|---:|---:|---:|---:|
| U04 | 228 | 131 | +$37.24 | −$4.80 | 34.64% |
| V04 | 175 | 106 | −$3.52 | −$0.14 | 11.61% |
| G15 | 179 | 108 | −$3.09 | −$0.32 | 7.23% |

At standard costs G15 lost all 32 long-block quiet ranges and 30 of 32 fast reversals. These weaknesses persisted in both experiments. Do not use the generator’s labels to trade. They describe an entire path and are unavailable when an order is placed.

[Market coverage](breadth.csv) · [Main summaries](summary.csv) · [Paired changes](paired.csv) · [Main accounts](results.csv) · [Price draws](draws.csv) · [Long-block study](long-summary.csv) · [Long-block accounts](long-results.csv)

## What failed on recorded bid and ask prices?

The local archive contains 6,416,280 quote updates from 15 sessions on December 4–24. No newer verified capture was available. The main timing uses a 150 ms check and 250 ms transit. Across six fixed settings and 64 variable delay schedules at each of three ceilings, all 210 G15 replays lost money. Repeated runs on one price history are dependent.

At 3.5% the main account won 2 of 11 trades, with nine stop exits, one target and one time exit. The six entries with no extra size reduction lost $34.63 together. Five reduced positions earned $0.58. The recorded net was −$34.05. Even adding back $4.46 in modeled costs leaves a loss of $29.59 on the same fills. Disabling any one source date failed to turn a single G15-P35 replay positive across 975 omission checks.

The longer quote resamples preserved five- or ten-session blocks. G15-P35 earned money on only 2 of 48 at main timing and 1 of 48 at variable timing. The only path profitable in both halves repeated December 9–15 seven times. The 15-day source allows very few distinct long blocks. More resampling cannot settle the live question.

[Detailed quote results](quotes/QUOTES.md) · [Main fills](quotes/trades.csv) · [Omitted dates](quotes/omission-summary.csv) · [Resampled schedules](quotes/schedule.csv)

## Which changes helped?

Each comparison varies a single part of G15 at 3.5%, except the position cap alone which starts from U04. The quote column uses the original sequence at main timing. No follow-up replaced the selected version.

| Rule | Historical net | Max drawdown | Median simulated net | Both halves / 768 | Quote net |
|---|---:|---:|---:|---:|---:|
| G15 | +$333.39 | 6.16% | −$5.91 | 160 | −$34.05 |
| U04 with only the 4× cap | +$615.55 | 8.37% | −$6.75 | 204 | −$9.62 |
| No extra size reductions | +$339.57 | 8.49% | −$5.32 | 171 | −$33.67 |
| No trailing | +$336.88 | 6.19% | −$7.63 | 155 | −$34.05 |
| Size down instead of vetoing weak confirmations | +$310.32 | 6.12% | −$1.59 | 189 | −$12.06 |

The last variation, G15D4, improved the median in fast reversals from −$16.58 to +$17.36 in the main simulations. Its long-block median in fast reversals was just +$0.87, while the quiet-range median dropped to −$17.51. Across all 384 longer paths its median was +$0.21 at standard costs and −$0.60 at higher costs. The same settings as G03 had missed the historical development requirement, earning money in 7 of 12 accounts. Treat this as a diagnostic.

Adding back modeled costs with G15’s fills and sizes held fixed lifts the overall simulated median from −$5.91 to +$2.88. Quiet ranges and fast reversals still lose at the median even with that adjustment. This calculation cannot capture how changing costs would change the orders. The full higher-cost replay does recalculate orders.

[Historical comparisons](removals.csv) · [Price comparisons](diagnostic-summary.csv) · [Quote comparisons](diagnostic-quote-summary.csv) · [Cost and confirmation sensitivity](sensitivity.csv)

## Next decision and verification

Keep U04, V04 and G15 frozen for validation. Use previously unseen chronological bid and ask prices and measured delays before any decision about real funds. Check whether smaller positions on weak confirmations still help without using hindsight to label future conditions. Pause live deployment while quote profitability remains unproven. This study did not set up automatic trading or monitoring.

The simulation uses a custom Python engine, one ounce per lot, 0.01 lot increments, a $0.22 spread, $0.10 adverse slippage per fill and a $0.07 round-trip fee per ounce in the base candle test. Higher costs use $0.32, $0.20 and $0.14 respectively. Recorded quotes supply the actual bid and ask. Candle extrema only approximate intraminute execution. [MetaTrader’s testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains the relevance of broker ticks and execution delays.

All 403 M1 research tests passed. Replays checked sizing, frozen quantities, cash and risk limits. The independent gap audit reconstructed brackets, order sizes and 365 G15 trailing adjustments. Earlier U04 and V04 historical controls matched. For reproduction use the archived project data and scripts in `scripts/research/` with prefix `m1_u04shield_`.

1. Run `fit.py`, then `history.py history` and `history.py windows` with that prefix.
2. Run `markets.py`, `long.py`, `gaps.py`, `quotes.py`, then `quotes.py --omit`.
3. Run `diagnostic_quotes.py`, `sensitivity.py`, `verify.py` and `view.py`.

The results package contains the reports, interactive dashboard and tables. Private source data and the executable trading program are excluded.
