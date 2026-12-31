# GoldLogic M1 · MT5 broker results for XAUUSD-STDc

**No account reached $2,000 within one or two months.** The best two-month finish was $1,260.17. The previous Trial 07 kept the highest full-history net profit, $228.29. Momentum 09 had the lowest maximum equity drawdown and highest median two-month finish among the 12 configurations. It earned $188.47 over the full broker history. Both strategies lost money with a one-second entry delay in the short MT5 tick sample.

[Interactive calendar chart](windows.html) · [Test plan](PLAN.md) · [All 192 MT5 history runs](comparison.csv) · [Checks for a replacement](checks.csv)

## Which change helped?

- **Breakouts alone** lost $111.01. When combined with the old entries, unrestricted 30-minute breakouts increased trades from 318 to 535, but the account lost $30.85. Requiring agreement from the last completed M5 and M15 candles raised that result to +$107.74.
- **Adding to winners** worked best in that confirmed setup. Momentum 09 required every open ticket to face the proposed direction and show at least 0.50R of net open profit. That means at least $2.50 for a ticket with $5 of original planned risk. Compared with Momentum 03, net rose by $80.74 and drawdown fell from 9.77% to 9.58%. This change also blocked opposite entries while a ticket was open. Momentum 03 allowed 42 such entries, so the improvement cannot be attributed to the profit threshold alone.
- **Longer holds and larger targets** produced the best individual stretch in Momentum 05. The $1,260.17 finish came from 65 trades from September 25 through November 24. The median two-month result was $1,000.33. In the full run only 26 tickets stayed open longer than 60 minutes. Applying the same 90-minute limit and 5R cap to Momentum 09 produced Momentum 10, which earned $24.85 less.

## Broker results

The full run uses February 2 through December 22, 2026, 231 sessions of XAUUSD-STDc one-minute prices. Each configuration starts with $1,000 equivalent. Drawdown measures the worst decline from a simulated equity peak, including unrealized losses. Adds count new tickets opened alongside positions already facing the same direction. The final three columns summarize 189 fresh, overlapping two-month windows at the base spread.

| Strategy | Trades | Adds | Full net | Max drawdown | Median end | Best end | Losing windows |
|---|---:|---:|---:|---:|---:|---:|---:|
| Trial 07, previous benchmark | 318 | 14 | +$228.29 | 13.98% | $992.13 | $1,219.20 | 103 |
| Previous entries, add at 0.50R | 310 | 3 | +$212.89 | 13.77% | $994.06 | $1,217.51 | 101 |
| 01 · Breakouts only | 376 | 97 | −$111.01 | 26.43% | $970.51 | $1,141.73 | 145 |
| 02 · Regular plus breakouts | 535 | 89 | −$30.85 | 15.66% | $985.57 | $1,165.84 | 136 |
| 03 · M5 and M15 confirmation | 483 | 65 | +$107.74 | 9.77% | $1,006.01 | $1,128.92 | 82 |
| 04 · Next M1 candle confirms | 375 | 25 | +$111.10 | 12.40% | $1,000.08 | $1,177.15 | 94 |
| 05 · Original entries, 90 minutes, 5R | 312 | 14 | +$162.33 | 16.55% | $1,000.33 | $1,260.17 | 94 |
| 06 · 30-minute breakout adds at 0.50R | 312 | 5 | +$205.73 | 13.77% | $994.06 | $1,211.00 | 101 |
| 07 · 30-minute breakout adds at 1R | 310 | 3 | +$206.48 | 13.34% | $995.67 | $1,205.75 | 100 |
| 08 · 10-minute breakout adds at 0.50R | 315 | 8 | +$200.91 | 14.19% | $992.70 | $1,211.00 | 108 |
| **09 · M5 and M15, add at 0.50R** | **438** | **39** | **+$188.47** | **9.58%** | **$1,020.17** | **$1,144.69** | **65** |
| 10 · As 09, 90 minutes, 5R | 429 | 45 | +$163.62 | 11.85% | $994.49 | $1,132.60 | 97 |

## What happened in Momentum 09

It executed 197 buys and 241 sells, averaging 1.90 trades per session. Up to three positions were open simultaneously. All open trades had the same direction. Peak combined planned risk at entry was 1.48%. Modeled costs totaled $242.63, already deducted from net results. The 60-minute maximum and 4R target cap match the previous benchmark.

| Entry type | Tickets | Net |
|---|---:|---:|
| Regular signal from flat | 205 | +$198.48 |
| Regular add | 4 | +$8.32 |
| Breakout from flat | 194 | −$36.17 |
| Breakout add | 35 | +$17.85 |

The 39 additions earned $26.17 collectively. These are contributions within one simulation. Deleting any category changes later opportunities and lot sizes. Matching by opening minute and side to Trial 07, 231 new entries lost $19.45, 111 missing trades had earned $17.28, and results on 207 common entries fell by $3.09. The overall shortfall was $39.81 using unrounded values. [Trade ledger](trades.csv) · [Reconciliation](versus-trial07.csv) · [Monthly net](months.csv)

## Short horizons and costs

The highest single-month ending balance in all base runs was $1,198.50 for Momentum 01, which lost money over the full history. For Momentum 09, 88 of 210 one-month windows lost money. The median one-month finish was $1,006.65, with a range from $940.51 to $1,125.98.

| Momentum 09 spread per ounce | Full net | Worst two-month end | Median end | Best end | Losing windows |
|---|---:|---:|---:|---:|---:|
| $0.16, hypothetical | +$196.25 | $942.13 | $1,028.96 | $1,138.15 | 66 of 189 |
| $0.22, base | +$188.47 | $936.29 | $1,020.17 | $1,144.69 | 65 of 189 |
| $0.32, wider | +$94.51 | $923.55 | $998.42 | $1,111.93 | 96 of 189 |

Each calendar window starts at $1,000 on a broker session date, includes inactive days and excludes the one- or two-month anniversary. Dates are clipped to the last day when necessary. Only complete periods are included. The windows overlap and are not independent forecasts. The script recalculates lot sizes and equity at entry for each restart, checking volume eligibility and available margin. No trade stays open overnight. [All base windows](windows.csv) · [Window summary](window-summary.csv) · [Three spreads](window-spreads.csv)

Even crediting all of each day's gross profit targets to its starting balance and ignoring losses left the highest intraday upper bound below $1,318 across all three spreads. The 252 [direct checks](window-audit.csv) replayed the original minute bars for each configuration's best, worst and middle windows, reproducing the ending balances and peak realized balances.

## Stability across samples

| Separate $1,000 starts | Trial 07 | Momentum 09 |
|---|---:|---:|
| February–June | −$72.30 | +$102.83 |
| July–December 22 | +$323.55 | +$77.88 |
| Doubled fees and slippage | +$102.27 | +$50.82 |
| Prior minute minimum spread plus $0.01 proxy | +$199.56 | +$164.92 |
| July–August broker, $0.22 spread | +$5.36 | +$2.43 |
| July–August broker, $0.37 spread | −$37.65 | −$27.72 |

## MT5 candles compared with recorded quotes

From December 4 through 15, 2026, the broker archive contains 3,710,032 time-ordered bid and ask quotes over eight sessions. Each row starts at $1,000 and uses the same dates and signals. The first row models a $0.22 spread on the minute bars. The others use the observed bid and ask, with the same modeled fees and slippage.

| Entry timing and data | Trial 07 trades | Trial 07 net | Momentum 09 trades | Momentum 09 net |
|---|---:|---:|---:|---:|
| Minute bars at the open | 5 | +$7.70 | 12 | +$9.78 |
| First available tick | 5 | +$7.48 | 12 | +$9.33 |
| First tick at least 1 second later | 3 | −$5.98 | 9 | −$12.55 |
| First tick at least 2 seconds later | 3 | −$5.72 | 10 | −$15.44 |
| First tick at least 5 seconds later | 4 | −$1.07 | 11 | −$12.05 |

The delay changes which quote is evaluated in the first ten seconds of each entry minute. It can change eligibility, size and later entries. These are sensitivity tests on archived quotes. They cannot establish the execution delay on the account. The 231-session comparison uses minute bars with modeled costs. Only the eight-session tick rows use observed bid and ask prices.

No new configuration passed all the MT5 criteria. Momentum 09 passed every criterion except exceeding the full-period net profit of Trial 07. The lower drawdown came with a $39.81 reduction in net profit. The same historical dates have been used in earlier studies.

## Execution and reproducibility

All simulations use 1:500 leverage, one ounce per lot, 0.01 lot increments, and a 0.50% stop budget based on the lower of balance and equity. The base model uses a $0.22 spread, $0.10 slippage each side and $0.07 round-trip fees per ounce. There is no escalation after losses. An individual stop, target shortened near support or resistance, 19:30 final exit, ten concurrent and daily entry limits and three-loss entry cutoff remain. Gaps can exceed the planned stop. Minute bars cannot establish exact intraminute price order. Stop hits take priority in ambiguous bars.

Use `scripts/research/m1_momentum.py` and `scripts/research/render_m1_momentum.py` in the project environment with the pinned private MT5 archives. For signal parity run `scripts/research/m1_momentum_fixtures.py` followed by `node scripts/research/verify_m1_momentum.cjs`. All 831,600 translated signal checks matched across 138,600 broker decision minutes and six signal modes. The returns come from offline Python replays. Version 1.08 is restricted to Strategy Tester and compiled cleanly. Native MT5 execution and independent forward results remain unverified.
