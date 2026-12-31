# U04 adaptive comparison | Sudden price gaps

**J12 met the 10% gap-loss threshold at 3 of 3 risk settings.** Its worst loss from a hypothetical 2% adverse price jump was 8.18% of pre-jump equity on J12-P40. This measures one of the study criteria. Larger jumps, execution delays and wider spreads could cause larger losses.

| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 263 | 30.80× | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| G15-P20 | 166 | 4.00× | 4.04× | 2.02% | 4.04% | 8.08% | 0 | 0 |
| G15D4-P20 | 378 | 4.00× | 4.02× | 2.01% | 4.02% | 8.05% | 0 | 0 |
| J12-P20 | 253 | 4.00× | 4.04× | 2.02% | 4.04% | 8.09% | 0 | 0 |
| U04-P35 | 241 | 53.92× | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| G15-P35 | 162 | 4.00× | 4.04× | 2.02% | 4.05% | 8.09% | 0 | 0 |
| G15D4-P35 | 371 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |
| J12-P35 | 245 | 4.00× | 4.05× | 2.03% | 4.05% | 8.11% | 0 | 0 |
| U04-P40 | 224 | 61.62× | 62.05× | 31.04% | 62.06% | 124.11% | 24 | 24 |
| G15-P40 | 161 | 4.00× | 4.09× | 2.04% | 4.09% | 8.18% | 0 | 0 |
| G15D4-P40 | 369 | 4.00× | 4.09× | 2.04% | 4.09% | 8.18% | 0 | 0 |
| J12-P40 | 251 | 4.00× | 4.09× | 2.04% | 4.09% | 8.18% | 0 | 0 |

At the 3.5% trade setting, U04 with only the 4× exposure cap (J12D1-P35) lost up to 2.03%, 4.06% and 8.11% under 0.5%, 1% and 2% jumps. This [separate diagnostic](cap.csv) matched the earlier replay with the same cap. See its [worst observations](cap-extremes.csv).

The gap columns show the largest immediate loss divided by equity just before a jump. Values above 100% signal possible account exhaustion. The model cannot establish a negative balance or liquidation price. Warnings count minutes when stressed equity reaches or falls below 20% of held margin, including nonpositive marks. Consecutive minutes can involve the same positions.

The order multiple divides the total ask value of all open lots, including the new order, by the smaller of balance and equity. The held multiple divides their current bid value by net liquidation equity. Costs and price changes can raise exposure after entry.

## Checks on the selected strategy

| Strategy | Orders constrained by cap | Eligible for trailing | Trades tightened | Stop changes | Minutes with every stop crossed by 2% jump |
|---|---:|---:|---:|---:|---:|
| J12-P20 | 191 of 253 | 168 | 41 | 136 | 4,982 of 4,987 |
| J12-P35 | 237 of 245 | 166 | 40 | 135 | 5,005 of 5,010 |
| J12-P40 | 245 of 251 | 168 | 41 | 136 | 5,090 of 5,095 |

We reconstructed the decision for each filled order from completed bars and the account at submission. We checked confirmations, volatility, the closed balance peak, order sizing, original stops and targets, combined and daily budgets, and stop updates. An order counts as constrained when the gross limit reduces its risk-based quantity before rounding down to 0.01 lots. Drive trades kept their original stops.

## Method and limits

Every $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026. We captured positions after opening fills, exits and any stop updates, before the minute’s high and low. Each independent jump moves the bid down for buys or up for sells, rounded outward to cents. The ask remains $0.22 higher. No fill at a skipped stop price is assumed.

All positions are marked at their executable side. Both equity marks incorporate $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. Margin uses entry quotes at 1:500. Each shock starts from a fresh copy of the holdings. The loss figures measure exposure only. They do not estimate event probabilities, realized drawdown or broker liquidation outcomes.

Control executions matched separate replays in the earlier engine. All 18 U04 and G15 gap summaries matched the prior results. Replaying the selected strategy without the observer reproduced its ledger at all three settings.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_u04blend_gaps.py`.
