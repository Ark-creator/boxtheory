# Gold entry filters under sudden adverse price moves

Each gap column shows the largest drop from equity just before a hypothetical jump. The study allows up to a 10% loss in the 2% jump.

| Strategy | Fills | Exposed minutes | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% | Equity ≤ $0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q-P35 | 370 | 6,497 | 4.04× | 2.02% | 4.04% | 8.07% | 0 | 0 |
| U04-P35 | 241 | 4,472 | 54.25× | 27.13% | 54.26% | 108.50% | 3,925 | 3 |
| UE48-P35 | 365 | 6,450 | 4.83× | 2.42% | 4.83% | 9.67% | 0 | 0 |
| LE01-P35 | 37 | 441 | 2.00× | 1.00% | 2.00% | 3.99% | 0 | 0 |
| LE02-P35 | 112 | 1,638 | 1.97× | 0.99% | 1.97% | 3.94% | 0 | 0 |
| LE03-P35 | 43 | 623 | 1.97× | 0.98% | 1.97% | 3.93% | 0 | 0 |
| LE04-P35 | 181 | 3,624 | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| LE05-P35 | 246 | 4,465 | 4.05× | 2.03% | 4.05% | 8.11% | 0 | 0 |
| LE06-P35 | 245 | 4,612 | 4.84× | 2.42% | 4.84% | 9.67% | 0 | 0 |

The last two columns count exposed minute opens in the 2% test. A loss above 100% indicates possible account exhaustion. No account was continued at a stressed value. Adjacent minutes can involve the same trades, so counts cannot estimate odds.

## Effect of the combined filter

The filter kept 912 of 1,279 proposals before applying the original entry checks. Fewer trades still left both strategies exposed to a similar loss on the worst jump.

- LE05 reduced E03Q fills from 370 to 246. The largest loss on a 2% jump went from 8.072% to 8.108%.
- LE06 reduced UE48 fills from 365 to 245. The largest loss on a 2% jump went from 9.668% to 9.674%.

## Method

The replay uses 231 archived MT5 sessions from February 2 through December 22, 2026, starting at $1,000 with 1:500 leverage. Order exposure divides total ask value by the smaller of equity and balance. While held, exposure uses bid value divided by net liquidation equity.

After opening fills, exits and stop updates, we shocked a fresh copy of each exposed minute before processing its high and low. Bids fell for buys and rose for sells, rounded outward to cents. The spread stayed at $0.22. The marks include $0.10 slippage per fill and $0.07 round-trip fees per ounce. Stops can be crossed. Margin warnings use a diagnostic threshold of 20% of margin held. Actual liquidation and execution are unknown.

We independently reconstructed each filter on closed candles and verified every veto. We matched the standard-cost ledger, stop updates and three earlier controls, and rechecked decisions, lot sizes, risk limits and active positions from the archived bars.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

With the local candle archives and the study’s history, trades and stops CSVs, run `mt5_bridge\.venv\Scripts\python.exe -B scripts\research\m1_levelentry_gaps.py` from the project root.
