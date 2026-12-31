# U04 | Adverse price gaps

We tested an abrupt 0.5%, 1% or 2% adverse price move at each exposed minute open. The table shows the largest loss as a percentage of equity immediately before the move. A result over 100% indicates possible account exhaustion. The model cannot establish a negative account balance, a liquidation price or the likelihood of such a move.

| Strategy | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 4,801 | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| V04-P20 | 3,082 | 6.08× | 3.04% | 6.08% | 12.15% | 0 | 0 |
| U04-P35 | 4,472 | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| V04-P35 | 2,954 | 6.11× | 3.06% | 6.11% | 12.22% | 0 | 0 |
| U04-P40 | 4,190 | 62.05× | 31.04% | 62.06% | 124.11% | 24 | 24 |
| V04-P40 | 2,885 | 6.06× | 3.03% | 6.06% | 12.12% | 0 | 0 |

The last two columns count minutes with open positions. Warnings include every mark at or below 20% of held margin, including nonpositive values. Consecutive observations can represent the same positions.

For V04-P40, a 2% jump would have crossed every live stop at 2,883 of 2,885 exposed minute opens. The 6× order limit restricts the quantity at risk. A trailing stop cannot ensure a fill at the trigger if the price jumps past it.

- U04-P40 reached its largest percentage loss under a 2% jump at 2026-09-22 10:48 broker time. A move from $4,314.05 to $4,400.34 on the bid cost $3,029.64 against $2,441.13 of equity in this scenario.
- V04-P40 reached its largest percentage loss under a 2% jump at 2026-03-09 10:12 broker time. A move from $5,099.51 to $5,201.51 on the bid cost $128.52 against $1,060.04 of equity in this scenario.

## How to interpret this test

Each $1,000 account uses the 231 MT5 sessions from February 2 to December 22, 2026. Exposure is total bid value of all open lots divided by current net liquidation equity. The observer records live stops after opening fills, exits and stop updates, before the minute’s high and low. We verified every remaining quantity, final stop, margin and archived bid quote. We also rebuilt all eligible trailing stops from the preceding 14 completed candles and checked each move against the account log.

At each observation the bid jumps down for buys or up for sells, rounded outward to cents. The ask stays $0.22 above the bid. Every position is valued at the executable side, with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. A stop crossed by the jump has no assumed fill at a skipped price. We calculate margin on entry quotes using 1:500 leverage.

Every shock starts from a fresh copy of the historical portfolio. The test estimates exposure to sudden moves only. It omits spread widening, execution delays and the broker’s liquidation sequence. The largest gap loss is separate from historical drawdown.

The instrumented and standard replays matched for all six accounts. All nine original U04 summaries matched the earlier gap tests.

[All results](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_u04adaptive_gaps.py`.
