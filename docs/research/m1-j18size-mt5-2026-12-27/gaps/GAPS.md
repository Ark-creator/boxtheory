# J18 | Exposure to sudden price gaps

**A48-P35 met the 10% loss threshold for a hypothetical 2% adverse jump.** The percentages below show each account’s worst immediate loss relative to equity just before a jump. They describe sensitivity to the chosen shocks, separately from historical drawdown.

| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U04-P35 | 241 | 53.92× | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| J18-P35 | 325 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| JU-P35 | 250 | 53.92× | 54.25× | 27.14% | 54.27% | 108.52% | 3 | 3 |
| F48-P35 | 324 | 4.80× | 4.89× | 2.45% | 4.89% | 9.79% | 0 | 0 |
| F80-P35 | 286 | 8.00× | 8.10× | 4.05% | 8.11% | 16.21% | 0 | 0 |
| F120-P35 | 266 | 12.00× | 12.21× | 6.11% | 12.22% | 24.43% | 0 | 0 |
| A48-P35 | 356 | 4.80× | 4.86× | 2.43% | 4.86% | 9.72% | 0 | 0 |
| A80-P35 | 349 | 8.00× | 8.16× | 4.08% | 8.16% | 16.32% | 0 | 0 |
| A120-P35 | 353 | 12.00× | 12.38× | 6.19% | 12.38% | 24.76% | 0 | 0 |

JU keeps U04 sizing and uses J18 exits. J18 itself has a 4× limit. F48, F80 and F120 use fixed limits of 4.8×, 8× and 12×. A48, A80 and A120 use the same respective maxima with lower limits of 2× or 4×.

A loss above 100% signals potential account exhaustion. It does not establish a negative account balance or a liquidation price. Warnings count minutes when stressed equity reaches or falls below 20% of the held margin, including any nonpositive marks. Consecutive observations can describe the same positions.

## Adaptive limits on filled orders

| Strategy | 2× | 4× | Higher limit | Actual exposure over 4× | Orders constrained by limit | Trades tightened | Stop changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| A48-P35 | 177 | 76 | 103 | 99 | 345 of 356 | 74 | 237 |
| A80-P35 | 191 | 69 | 89 | 86 | 327 of 349 | 73 | 233 |
| A120-P35 | 221 | 51 | 81 | 78 | 315 of 353 | 73 | 236 |

The first three columns of counts show which limit applied to each fill. An order counts as constrained if the gross limit reduced the risk-based quantity before rounding down to 0.01 lots. At submission, exposure divides the ask value of all open lots including the new order by the smaller of balance and equity. While held, it divides current bid value by net liquidation equity. A later change in prices or equity can raise this ratio above the order limit.

## Method and checks

Each $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026, with 1:500 modeled leverage. We capture all held tickets after opening fills, stop changes and exits, before the minute’s high and low. Each independent shock starts from a copy of that snapshot. The bid jumps down for buys or up for sells, rounded outward to cents. We keep the ask $0.22 higher and mark positions on their executable side, including $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce in both equity marks. There is no assumed stop fill at a skipped price.

We rebuilt the adaptive decisions for each fill from closed candles and the account before entry. We checked position sizes, aggregate limits, original brackets, daily budgets, live stops and every trailing change. U04 and J18 matched their original ledgers and all six prior gap summaries. JU matched a separate replay using the earlier J18 exit model with U04 risk sizing and no binding gross limit.

The shocks do not estimate event probabilities, broker liquidation outcomes or future returns. Larger gaps, wider spreads or delayed fills may cause larger losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_j18size_gaps.py`.
