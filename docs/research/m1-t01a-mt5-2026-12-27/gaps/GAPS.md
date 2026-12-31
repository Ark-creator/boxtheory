# T01A | Sudden price gaps

Each percentage is the largest immediate loss relative to equity just before a hypothetical adverse jump. We tested every minute open with positions on the base MT5 candle replay from February 2 to December 22, 2026. Each account started at $1,000.

| Profile | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Margin warnings at 2% | Nonpositive marks at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|
| T01A-P20 | 4,857 | 6.048× | 3.025% | 6.049% | 12.096% | 0 | 0 |
| T01A-P25 | 4,837 | 6.046× | 3.024% | 6.047% | 12.093% | 0 | 0 |
| T01A-P30 | 4,791 | 6.048× | 3.025% | 6.049% | 12.097% | 0 | 0 |
| T01A-P35 | 4,901 | 6.102× | 3.051% | 6.102% | 12.203% | 0 | 0 |
| T01A-P40 | 4,862 | 6.084× | 3.043% | 6.085% | 12.169% | 0 | 0 |

At 2026-03-20 17:11 broker time, the largest P40 percentage loss under a 2% jump was $143.94 on $1,182.88 of equity. The bid moved from $4,613.38 to $4,705.65 in this scenario. The jump crossed 1 of 1 open stops.

The 6× limit applies to the combined order value at submission. The exposure column uses the bid value of all open positions divided by current net liquidation equity. Price moves and costs can lift this ratio above six. A larger planned risk budget can still run into the same quantity limit. A stop cannot guarantee execution at a skipped price.

## Method and checks

Each observation follows the minute’s opening exits and fills and precedes its high and low. The bid jumps down for longs or up for shorts, rounded outward to cents. We hold the spread at $0.22 and value all open positions at the executable side, with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Both equity marks include these costs.

We flag a warning if the stressed mark reaches or falls below 20% of held margin, using 1:500 leverage on entry quotes. Counts are in minutes and include any nonpositive marks. Each minute is a separate scenario and consecutive minutes may describe the same tickets. These results measure sensitivity only. They do not estimate probabilities, realized drawdown or broker liquidation outcomes. Wider spreads, larger jumps and delays remain possible.

Every observed fill matched a second replay. We checked archived minute opens, open quantities, margin and costs. All three P20 shocks matched the earlier T01A control.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_t01a_gaps.py`.
