# U04 protection | Sudden price gaps

**G15 met the 10% gap-loss threshold at 3 of 3 risk settings.** The largest simulated loss on G15 from a 2% adverse jump was 8.18% of equity just before the jump, on G15-P40. This checks one condition in the research plan. A larger move, wider spread or execution delay could cause a greater loss.

| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 263 | 30.80× | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| V04-P20 | 148 | 6.00× | 6.08× | 3.04% | 6.08% | 12.15% | 0 | 0 |
| G15-P20 | 166 | 4.00× | 4.04× | 2.02% | 4.04% | 8.08% | 0 | 0 |
| U04-P35 | 241 | 53.92× | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| V04-P35 | 130 | 6.00× | 6.11× | 3.06% | 6.11% | 12.22% | 0 | 0 |
| G15-P35 | 162 | 4.00× | 4.04× | 2.02% | 4.05% | 8.09% | 0 | 0 |
| U04-P40 | 224 | 61.62× | 62.05× | 31.04% | 62.06% | 124.11% | 24 | 24 |
| V04-P40 | 130 | 6.00× | 6.06× | 3.03% | 6.06% | 12.12% | 0 | 0 |
| G15-P40 | 161 | 4.00× | 4.09× | 2.04% | 4.09% | 8.18% | 0 | 0 |

The gap columns show the largest immediate loss as a share of pre-jump equity. Losses above 100% indicate possible exhaustion of equity. The model cannot establish a negative account balance, liquidation price or likelihood of such a move. Warnings count minutes when stressed equity reached or fell below 20% of held margin, including nonpositive marks. Consecutive minutes can involve the same trades.

At submission, exposure divides the ask value of all open lots including the new order by the smaller of balance and equity. While held, it divides bid value by net liquidation equity. Costs and subsequent price changes can lift that ratio above the initial limit.

## Sizing and stop checks

| Strategy | 4× cap | 2× cap | 1× cap | 0.5× cap | Orders constrained by cap | Trades tightened | Stop changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| G15-P20 | 89 | 63 | 14 | 0 | 122 of 166 | 34 | 121 |
| G15-P35 | 83 | 63 | 16 | 0 | 156 of 162 | 34 | 128 |
| G15-P40 | 82 | 63 | 16 | 0 | 158 of 161 | 33 | 116 |

The four cap columns count filled orders by the ceiling in effect at submission. We independently reconstructed order quantities, the original stop and target, combined and daily commitments and applicable stop changes. For the selected rule we rebuilt the confirmation, volatility and drawdown reductions. An order counts as constrained if the gross limit reduced available lots before rounding down to 0.01.

## Method and limits

Each $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026. At every exposed minute open we recorded all positions after opening fills, exits and any stop updates, before the minute’s high and low. From each snapshot we applied separate adverse jumps, down for buys and up for sells, rounded outward to cents. No fill at a skipped stop price is assumed.

The ask stays $0.22 above the bid. We mark every position on its executable side with $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. Both equity marks include costs. Margin uses entry quotes at 1:500. Each jump starts from a fresh copy of the historical holdings. This estimates exposure to isolated jumps. It does not measure realized drawdown or simulate a broker liquidation sequence.

All nine accounts matched the corresponding standard replay. All 18 U04 and V04 gap checks matched the earlier hybrid study.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_u04shield_gaps.py`.
