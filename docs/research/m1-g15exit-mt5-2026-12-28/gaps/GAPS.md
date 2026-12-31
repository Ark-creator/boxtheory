# Exposure and sudden price gaps for G15D4 and J18 exits

We moved gold against all positions at each exposed minute open. Each gap column shows the largest immediate loss as a share of equity just before the move. The study limit is a loss of 10% of equity in the 2% price jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 371 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |
| J18-P35 | 325 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| F48-P35 | 324 | 4.80× | 4.89× | 2.45% | 4.89% | 9.79% | 0 | 0 |
| U04-P35 | 241 | 53.92× | 54.25× | 27.13% | 54.26% | 108.50% | 3 | 3 |
| GJ4-P35 | 374 | 4.00× | 4.02× | 2.01% | 4.02% | 8.05% | 0 | 0 |
| G48-P35 | 369 | 4.80× | 4.88× | 2.44% | 4.88% | 9.75% | 0 | 0 |
| GJ48-P35 | 371 | 4.80× | 4.86× | 2.43% | 4.86% | 9.71% | 0 | 0 |

A loss above 100% means the hypothetical move could exhaust the account. The uncapped mark cannot establish a broker liquidation price or a negative balance.

Warnings count minute opens where stressed equity is at or below 20% of margin held at the time, including nonpositive marks. Consecutive minutes can involve the same tickets. We calculate margin at 1:500 on the entry quote.

## Order size and route checks

| Strategy | Full risk | Half | Quarter | Eighth | Above 4× | Cap constrained |
|---|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 83 | 208 | 75 | 5 | 0 | 362 of 371 |
| J18-P35 | 325 | 0 | 0 | 0 | 0 | 317 of 325 |
| F48-P35 | 324 | 0 | 0 | 0 | 315 | 308 of 324 |
| U04-P35 | 241 | 0 | 0 | 0 | 234 | 0 of 241 |
| GJ4-P35 | 74 | 199 | 89 | 12 | 0 | 365 of 374 |
| G48-P35 | 75 | 206 | 80 | 8 | 70 | 351 of 369 |
| GJ48-P35 | 72 | 194 | 92 | 13 | 67 | 352 of 371 |

Each risk fraction scales the normal ticket budget and gross ceiling together. Full risk means no additional reduction under G15D4. The underlying budget still varies with signal quality and previous losses. The last column counts fills where the ceiling reduced size before rounding down to 0.01 lots.

At submission the gross multiple divides total ask value including the new order by the smaller of equity and balance. While held it divides current bid value by net liquidation equity. Changes in price and costs can lift it above the original cap.

## Stop changes

| Strategy | Drives | Eligible tickets | Tickets tightened | Changes |
|---|---:|---:|---:|---:|
| G15D4-P35 | 70 | 371 | 91 | 289 |
| J18-P35 | 59 | 266 | 69 | 228 |
| F48-P35 | 60 | 264 | 67 | 224 |
| U04-P35 | — | 0 | 0 | 0 |
| GJ4-P35 | 72 | 302 | 75 | 238 |
| G48-P35 | 71 | 369 | 91 | 284 |
| GJ48-P35 | 76 | 295 | 74 | 233 |

G15D4 and G48 allow trailing on every entry. GJ4, GJ48, F48 and J18 keep the original stop on sustained directional moves. U04 keeps the original stop throughout. A single position can have multiple stop changes. A tightened stop may still be crossed in a jump.

## Method and limits

The candle replay covers 231 archived MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000. We check the entire book immediately after opening fills, exits and stop changes, before each minute’s high and low. A fresh copy takes each jump. Bid falls for buys and rises for sells, rounded outward to cents. The ask stays $0.22 higher. Both equity marks use the executable side and include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. There is no assumed execution at a skipped stop price.

We reconstructed confirmation, volatility and account reductions from completed candles and the pre-order account. We checked proposals, initial brackets, daily and combined risk, order sizes, open quantities and individual stop changes. Four control ledgers and twelve control gap tests matched their earlier studies.

These hypothetical losses measure sensitivity to a jump at the observed exposures. They do not estimate event probabilities, realized drawdown or broker liquidation. A larger jump, a wider spread or a delayed exit could increase losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_g15exit_gaps.py`.
