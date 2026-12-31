# Gold M1 | Adverse gap stress

**A stop can be crossed before the next executable price.** The percentages below are the largest uncapped losses relative to equity immediately before a hypothetical move. A value above 100% means the modeled price change could exhaust the account. It does not establish a negative account balance, broker liability or liquidation price.

P20 retains 2% per trade with 3% combined and daily budgets. A40 increases only the combined budget to 4%. D40 raises both budgets to 4%. P25 through P40 also raise the per-trade ceiling to 2.5%, 3%, 3.5% and 4%, respectively. S40 increases trade risk only on the strongest tier.

| Profile | Peak exposure | 0.5% gap | 1% gap | 2% gap | Margin warnings at 2% | Nonpositive marks at 2% |
|---|---:|---:|---:|---:|---:|---:|
| B02-P20 | 39.93× | 19.97% | 39.93% | 79.86% | 0 | 0 |
| B02-A40 | 39.93× | 19.97% | 39.93% | 79.86% | 0 | 0 |
| B02-D40 | 31.25× | 15.63% | 31.26% | 62.51% | 0 | 0 |
| B02-P25 | 49.97× | 25.00% | 49.98% | 99.96% | 1 | 0 |
| B02-P30 | 60.03× | 30.03% | 60.04% | 120.08% | 1 | 1 |
| B02-P35 | 70.13× | 35.07% | 70.13% | 140.27% | 4 | 4 |
| B02-P40 | 80.25× | 40.14% | 80.26% | 160.51% | 25 | 25 |
| B02-S40 | 80.24× | 40.13% | 80.25% | 160.49% | 9 | 9 |
| U04-P20 | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| U04-A40 | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| U04-D40 | 31.26× | 15.63% | 31.27% | 62.53% | 0 | 0 |
| U04-P25 | 38.68× | 19.35% | 38.69% | 77.37% | 0 | 0 |
| U04-P30 | 46.46× | 23.24% | 46.47% | 92.94% | 0 | 0 |
| U04-P35 | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| U04-P40 | 62.05× | 31.04% | 62.06% | 124.11% | 24 | 24 |
| U04-S40 | 62.06× | 31.04% | 62.07% | 124.13% | 8 | 8 |

Each count is in minutes with open positions. The margin column includes all nonpositive marks. Adjacent minutes can describe the same position. Counts across scenarios overlap.

- B02-P40 had 25 nonpositive marks across 5 dates under the 2% test. Its largest percentage shock was at 2026-06-15 10:34 broker time, with 35.86 lots open and $1,928.01 of pre-shock equity.
- U04-P40 had 24 nonpositive marks across 4 dates under the 2% test. Its largest percentage shock was at 2026-09-22 10:48 broker time, with 35.11 lots open and $2,441.13 of pre-shock equity.

## Method and limits

We replayed each $1,000 account on the 231 MT5 sessions from February 2 to December 22, 2026. The observation occurs immediately after the minute’s opening fills and exits, before its high and low. All open trades share one direction. Exposure uses total bid notional divided by net liquidation equity.

At each observation the bid jumps down for buys or up for sells, rounded outward to cents. The ask remains $0.22 higher. Every position is marked at its executable side with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Both equity marks include the costs. A crossed stop receives no assumed fill at a skipped price.

The warning threshold is 20% of margin held before liquidation, calculated at 1:500 from entry quotes. This diagnostic allows a positive mark to be below that threshold. Nonpositive marks are separately flagged. We neither model the broker’s liquidation sequence nor assume further trading after a shock. Each test uses a fresh copy of the historical position. The results provide no estimate of realized drawdown or probabilities. Spread widening, execution delays and larger gaps remain possible.

[All three gap sizes](summary.csv) · [Worst observations](extremes.csv) · [All flagged minutes](incidents.csv)

Reproduce with `scripts/research/m1_exposure4_gaps.py` and the private archives.
