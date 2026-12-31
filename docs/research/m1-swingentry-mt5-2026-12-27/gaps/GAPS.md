# Swing entry timing | Sudden price gaps

We compared the H01 hybrid, its swing-only branch H01D2 and the selected entry filter W02. Each account started at $1,000 over 231 archived MT5 sessions from February 2 to December 22, 2026. We applied one adverse jump at a time to all positions held just after a minute opened. Percentages show the largest immediate loss relative to equity just before the jump.

| Strategy | Trades | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| H01-P20 | 243 | 4,697 | 6.08× | 3.04% | 6.08% | 12.17% | 0 | 0 |
| H01D2-P20 | 169 | 3,475 | 6.05× | 3.03% | 6.05% | 12.10% | 0 | 0 |
| W02-P20 | 112 | 2,360 | 6.04× | 3.02% | 6.04% | 12.08% | 0 | 0 |
| H01-P35 | 229 | 4,590 | 6.07× | 3.04% | 6.07% | 12.15% | 0 | 0 |
| H01D2-P35 | 164 | 3,415 | 6.05× | 3.03% | 6.05% | 12.10% | 0 | 0 |
| W02-P35 | 112 | 2,366 | 6.05× | 3.02% | 6.05% | 12.10% | 0 | 0 |
| H01-P40 | 230 | 4,562 | 6.07× | 3.03% | 6.07% | 12.13% | 0 | 0 |
| H01D2-P40 | 165 | 3,415 | 6.07× | 3.04% | 6.07% | 12.14% | 0 | 0 |
| W02-P40 | 112 | 2,366 | 6.05× | 3.03% | 6.05% | 12.11% | 0 | 0 |

For W02-P40, a 2% jump would have crossed every open stop at 2,364 of 2,366 exposed minute opens. Orders can fill beyond the stop if the price jumps past it.

The 6× cap limits combined position value at submission. Peak exposure divides current bid value by live net liquidation equity. Price moves and costs can lift this ratio above six after entry. Warnings count minute opens when stressed equity reaches or falls below 20% of held margin, including nonpositive marks. Consecutive observations can involve the same trades.

## Method and checks

We recorded every open ticket after opening fills, exits and any stop updates, before the high and low. The bid jumps down for buys or up for sells, rounded outward to cents. The ask stays $0.22 higher. Equity marks use the executable side with $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. Both equity marks include costs. Margin uses entry quotes at 1:500.

We reconstructed W02 from pre-entry information and replayed the filtered signals in the earlier H01D2 engine. Fills, costs, lots, brackets, risk limits and equity drawdown matched. Both swing-only models retained their original stops. The H01 reference trailed only eligible trend trades, and all nine H01 gap tests matched the earlier results.

Each jump starts from a fresh copy of the historical holdings. These isolated shocks measure sensitivity. They do not estimate realized drawdown, event probabilities or broker liquidation outcomes. Larger gaps, wider spreads and delays remain possible.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_swingentry_gaps.py`.
