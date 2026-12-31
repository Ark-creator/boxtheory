# Why the December quote replays lost money

**All three models lost money on the December candles before adding execution delays.** Changing from a fixed $0.22 spread to the recorded spread cost less than $0.40 in each instant replay. Fees and slippage erased a small T01A gain. Both other models lost even with fees and slippage removed.

## One price history, six execution settings

The 6,416,280 recorded MT5 quotes from December 4–24, 2026 produced 20,474 one-minute bid candles. Their timestamps, open, high, low, close and bid-change counts matched the broker archive. All three models used the same 71 candidate signals and a fresh $1,000 account with 1:500 modeled leverage for every replay. The table gives net USD, completed trades and maximum equity drawdown.

| Setting | U04 | U01B | T01A |
|---|---:|---:|---:|
| M1 candles at fixed spread | −61.19 / 18 / 9.22% | −20.59 / 17 / 4.96% | −0.85 / 14 / 3.48% |
| Bid ticks at fixed spread, instant | −62.80 / 18 / 9.35% | −21.64 / 17 / 5.05% | −1.92 / 14 / 3.55% |
| Recorded bids and asks, instant | −63.08 / 18 / 9.36% | −21.82 / 17 / 5.05% | −2.31 / 14 / 3.56% |
| Add 150 ms price check | −48.00 / 17 / 8.53% | −20.15 / 17 / 4.85% | −4.34 / 13 / 1.96% |
| Add 250 ms transit | −46.82 / 17 / 8.47% | −19.47 / 17 / 4.83% | −3.99 / 13 / 1.96% |
| Remove fees and slippage, keep both delays | −39.37 / 17 / 8.59% | −11.34 / 17 / 4.60% | +1.97 / 13 / 1.90% |

Candle fills use bar extremes with conservative stop priority. The second step also introduces the tick order checks. It kept all the same entries. Drawdown on candles assumes an order of extremes, while ticks provide the recorded sequence. The 150 ms check changed which orders filled. Its effects depend on the particular sequence, including which losses reduced later size and which profits paused entries.

## What changed on T01A

The price check moved net by −$2.03. Of 14 instant trades, four disappeared and three different trades opened. Removing four trades added $17.12 and the new trades lost $15.46. At the ten shared entries, entry and exit prices added $0.09 at the previous size. Changed quantities cost $3.77. The subsequent 250 ms transit added $0.35 without changing entry eligibility.

At the main timing, holding entries, exits and quantities fixed, T01A earned $1.34 before $1.38 in fees and $3.95 in modeled slippage, including the effect of the spread. The separate zero-cost rerun changed sizes, adding another $0.63. U04 and U01B lost $36.44 and $12.43 before fees and slippage with their original trades held fixed. No stage removes the bid/ask spread.

## Where the losses occurred

| Main replay | BUY net | SELL net | Range net | Trend net | Neutral net |
|---|---:|---:|---:|---:|---:|
| U04 | −$8.53 | −$38.29 | −$32.06 | −$2.63 | −$12.13 |
| U01B | −$3.91 | −$15.56 | −$19.36 | +$8.48 | −$8.59 |
| T01A | −$7.68 | +$3.69 | −$23.17 | +$23.12 | −$3.94 |

Each model lost on five of six range trades. U04 lost $33.66 on six breakout sells. T01A lost $19.15 on five SMA100 entries and gained $22.58 from a single failed breakout. Side, setup and regime are different views of the same trades. This is descriptive evidence from only 15 sessions. No rules were fitted here.

In the CSVs, period 0 denotes failed breakouts, 1 denotes momentum breakouts with a retest on buys, 21 denotes EMA25 pullbacks, and 100 or 200 denotes the corresponding moving average. For matched trades, price and direct-cost changes are valued at the previous size, then the size change at the new per-ounce result. Dropped and added tickets contribute their entire signed change. The attribution depends on the order of the tests.

[Runs](runs.csv) · [Step changes](changes.csv) · [Matched trades](matches.csv) · [Signal decisions](decisions.csv) · [Ledger](trades.csv) · [Breakdowns](breakdown.csv)

Reproduce with `scripts/research/m1_stability_bridge.py` and the existing private archive. The three main outcomes and U04 instant replay matched the previous study. All runs were offline.
