# Exposure to a sudden adverse move in gold

Each gap column shows the largest drop from equity just before a hypothetical jump. The study allows up to a 10% loss in the 2% jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% | Equity ≤ $0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q-P35 | 370 | 4.00× | 4.04× | 2.02% | 4.04% | 8.07% | 0 | 0 |
| U04-P35 | 241 | 53.92× | 54.25× | 27.13% | 54.26% | 108.50% | 3,925 | 3 |
| UEdef-P35 | 369 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| UE48-P35 | 365 | 4.80× | 4.83× | 2.42% | 4.83% | 9.67% | 0 | 0 |
| UE80-P35 | 364 | 8.00× | 8.07× | 4.04% | 8.07% | 16.15% | 696 | 0 |

The last two columns count exposed minute opens in the 2% test. A loss above 100% indicates possible account exhaustion. No account was continued at a stressed value. Adjacent minutes can involve the same trades, so counts cannot estimate odds.

- UE48-P35 used aggressive sizing on 34 fills. Of 6,450 exposed minutes, 1,068 included an aggressive trade. In those minutes, 0 shocks cost more than 10% of equity.
- UE80-P35 used aggressive sizing on 26 fills. Of 6,339 exposed minutes, 871 included an aggressive trade. In those minutes, 696 shocks cost more than 10% of equity.

## Method

The replay uses 231 archived MT5 sessions from February 2 through December 22, 2026, starting at $1,000 with 1:500 leverage. Order exposure divides total ask value by the smaller of equity and balance. While held, exposure uses bid value divided by net liquidation equity.

After opening fills, exits and stop updates, we shocked a fresh copy of each exposed minute before processing its high and low. Bids fell for buys and rose for sells, rounded outward to cents. The spread stayed at $0.22. The marks include $0.10 slippage per fill and $0.07 round-trip fees per ounce. Stops can be crossed. Margin warnings use a diagnostic threshold of 20% of margin held. Actual liquidation and execution are unknown.

We matched the standard-cost ledger, stop updates and two earlier controls, and rechecked decisions, lot sizes, risk limits and active positions from the archived bars.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

With the local candle archives and the study’s history, trades and stops CSVs, run `mt5_bridge\.venv\Scripts\python.exe -B scripts\research\m1_ueadaptive_gaps.py` from the project root.
