# Hybrid | Sudden price gaps

How much equity could an abrupt adverse price move erase? We applied one jump at a time to all open positions at every exposed minute open. The table shows the largest immediate loss as a percentage of equity just before the jump. A result over 100% signals possible account exhaustion. It does not establish a negative balance or a broker liquidation price.

| Strategy | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 4,801 | 30.90× | 15.46% | 30.91% | 61.81% | 0 | 0 |
| V04-P20 | 3,082 | 6.08× | 3.04% | 6.08% | 12.15% | 0 | 0 |
| H01-P20 | 4,697 | 6.08× | 3.04% | 6.08% | 12.17% | 0 | 0 |
| U04-P35 | 4,472 | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| V04-P35 | 2,954 | 6.11× | 3.06% | 6.11% | 12.22% | 0 | 0 |
| H01-P35 | 4,590 | 6.07× | 3.04% | 6.07% | 12.15% | 0 | 0 |
| U04-P40 | 4,190 | 62.05× | 31.04% | 62.06% | 124.11% | 24 | 24 |
| V04-P40 | 2,885 | 6.06× | 3.03% | 6.06% | 12.12% | 0 | 0 |
| H01-P40 | 4,562 | 6.07× | 3.03% | 6.07% | 12.13% | 0 | 0 |

Warnings count minutes when stressed equity reached or fell below 20% of held margin, including nonpositive marks. Consecutive minutes can involve the same trades.

The 6× limit on V04 and the hybrid applies at order submission. Peak exposure divides current bid value of the remaining lots by net liquidation equity. Costs and price changes can lift this ratio above six after submission.

## Selective trailing stops

| Hybrid | Total trades | Eligible for trailing | Trades tightened | Stop changes | Minutes with all stops crossed by 2% jump |
|---|---:|---:|---:|---:|---:|
| H01-P20 | 243 | 105 | 22 | 93 | 4,695 of 4,697 |
| H01-P35 | 229 | 93 | 17 | 62 | 4,588 of 4,590 |
| H01-P40 | 230 | 98 | 20 | 78 | 4,560 of 4,562 |

The hybrid trails only trend trades. We rebuilt each branch decision from pre-entry candles and reconstructed each eligible stop at later minute opens using ATR14 from completed candles. We verified every change against the trading log. A jump can skip a tightened stop. No fill at the skipped price is assumed.

## Method and checks

Each $1,000 account uses the 231 MT5 sessions from February 2 to December 22, 2026. The observer records the positions after opening fills, exits and stop updates, before each minute’s high and low. The bid jumps down for buys or up for sells, rounded outward to cents. The ask remains $0.22 above the bid. We mark every ticket on its executable side with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Both equity marks include costs. Margin uses entry quotes at 1:500.

Each jump starts from a fresh copy of the historical holdings. These isolated shocks measure sensitivity. They do not estimate realized drawdown, event probabilities or broker liquidation outcomes. Larger gaps, wider spreads and delays remain possible.

All nine accounts matched separate replays with the observer disabled. We checked open quantities, live stops, margin and bid quotes. The 18 U04 and V04 scenarios matched the earlier gap results.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_hybrid_gaps.py`.
