# XAUUSD M1 · Tenfold frequency and lot size

**Both faster strategies lost about 95% of the starting $1,000.** Each finished below its opening balance in every calendar month tested. Round 19 remains the tester default. This experiment used Python replays only, with no account connection or changes to the expert.

[All 39 scenarios](comparison.csv) · [M1 trade ledger](trades.csv) · [Recorded-quote ledger](tick-check.csv) · [Full results](validation.json)

## Continuous account, February 2 through December 22, 2026

The 231 broker sessions include days without trades. Each scenario starts with $1,000 USD equivalent and 1:500 margin, with no deposits. Drawdown includes open positions. The loss percentage and peak-to-trough drawdown use different starting points.

| Scenario | Trades | Per day | Net after costs | Ending balance | Max drawdown |
|---|---:|---:|---:|---:|---:|
| Original Round 19 | 314 | 1.36 | +$12.96 | $1,012.96 | 3.21% |
| Original signals, 10× lots, budget stop and trailing | 346 | 1.50 | −$191.69 | $808.31 | 25.44% |
| Original signals, 10× lots, margin stop and trailing | 347 | 1.50 | −$240.40 | $759.60 | 31.38% |
| First frequency test, budget stop | 2,893 | 12.52 | −$930.97 | $69.03 | 93.22% |
| First frequency test, margin stop | 2,805 | 12.14 | −$938.85 | $61.15 | 93.99% |
| **Faster, budget stop** | **3,241** | **14.03** | **−$948.34** | **$51.66** | **94.96%** |
| **Faster, margin stop** | **3,153** | **13.65** | **−$947.98** | **$52.02** | **95.04%** |

The original 538 signal candidates and eight-entry daily limit cannot produce 3,140 trades. The experiment kept original signals first and added two-candle M1 reversals aligned with completed M5 and M15 candles. It lifted the daily limits to 80 entries and 30 losing exits, retaining the two-position ceiling and spacing rules. Only 323 budget trades and 321 margin trades in the faster runs originated from Round 19 setups. The original strategy and the faster variants therefore have different signal mixes.

The [plan](PLAN.md) chose step 7 by entry count alone in February–April. After its full-period activity fell short, the [exploratory follow-up](FOLLOWUP.md) used step 5. Both tests reused earlier research data. Neither is independent validation. The [selection record](selection.json) shows all nine entry thresholds.

## Position size and cost

On every eligible signal, compute the previous 0.10% sizing rule at current capital and multiply the rounded lots by ten. Cap planned losses, including modeled execution costs, at either 60% of the scaled risk budget (initially $6) or 60% of the entry margin. Keep the original stop if tighter. The margin rule can risk more than $6. Stops may fill worse than requested.

One lot on the archived symbol represents one ounce. M1 cost per lot was $0.22 spread, $0.10 slippage each way and a $0.07 fee. As account values fell, position sizes also fell. The tenfold multiplier therefore did not keep costs at $1.12 per trade.

| Faster variant | Average lots | Avg. cost | Total modeled costs | Win rate | Avg. winner | Avg. loser |
|---|---:|---:|---:|---:|---:|---:|
| Budget | 0.626 | $0.307 | $994.65 | 58.62% | $0.88 | −$1.96 |
| Margin | 0.656 | $0.321 | $1,012.83 | 65.24% | $1.00 | −$2.74 |

Costs are already included in net results. A separate fixed 2.28-lot test kept the cost at $1.1172 per trade. With the budget stop, entries ceased after March 23 at $260.80 because the loss limit could no longer cover the minimum stop distance plus costs. With the margin stop, entries ceased after May 5 at $9.89 because of insufficient margin.

## Trailing stops and fill checks

On the first quote of each later minute, after processing gaps and expiry, the stop can tighten to protect roughly half of open net profit. It must leave the modeled $0.20 minimum distance to the quote and protect at least $0.01 per ounce after exit costs at a normal fill. M1 replays count a stop first if both brackets are touched. They cannot reconstruct the exact quote sequence. See [MetaTrader order mechanics](https://www.metatrader5.com/en/terminal/help/trading/general_concept) and [symbol stop distances](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants).

The faster M1 budget and margin runs had 1,586 and 1,796 profitable trailing exits respectively. Disabling trailing produced respective net losses of $963.10 and $953.37. Earlier exits also change which later signals are tradable. With trailing enabled and **original lot sizing**, the faster variants still lost $288.86 and $277.06.

In the separate eight-day replay of recorded bid/ask quotes from December 4–15, the budget version lost $107.60 on 120 trades and the margin version lost $102.44 on 116. Of the 49 and 66 trailing-stop exits, 3 and 4 respectively filled at a loss despite a stop set in profit. All-in losses exceeded the initial cap on 46 and 13 tickets respectively. The replay uses the first observed quote through a stop and adds modeled slippage. It is not an actual broker execution record. The tick period overlaps the longer test.

## Files and reproduction

Run `python -B scripts/research/m1_frequency.py` with the existing research environment and archived local inputs. It verifies the frozen count selection and the original Round 19 control, then writes the CSV and JSON results. In the ledger, times are broker labels, side 1 is buy and −1 is sell. The field `sl` is the last stop, `original_sl` is the initial capped stop and `usd` is net P&L. Tick cost estimates use the spread at entry. Actual tick exits in the simulation use the executable side of each subsequent quote. Scenarios restart separately and must not be added together.
