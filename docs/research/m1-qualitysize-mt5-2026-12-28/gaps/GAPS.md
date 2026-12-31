# Quality sizing and sudden price gaps

We moved gold against all positions at each exposed minute open. Each gap column shows the largest immediate loss as a share of equity just before the move. The study limit is a loss of 10% of equity in the 2% price jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 371 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |
| G15D4U-P35 | 378 | 3.00× | 3.02× | 1.51% | 3.02% | 6.04% | 0 | 0 |
| G15D4Q-P35 | 378 | 4.00× | 4.03× | 2.02% | 4.03% | 8.07% | 0 | 0 |
| G15D4R-P35 | 376 | 4.00× | 4.03× | 2.02% | 4.03% | 8.07% | 0 | 0 |
| E02-P35 | 338 | 4.00× | 4.05× | 2.02% | 4.05% | 8.09% | 0 | 0 |
| E02U-P35 | 353 | 3.00× | 3.02× | 1.51% | 3.02% | 6.05% | 0 | 0 |
| E02Q-P35 | 350 | 4.00× | 4.05× | 2.02% | 4.05% | 8.10% | 0 | 0 |
| E02R-P35 | 352 | 4.00× | 4.04× | 2.02% | 4.04% | 8.08% | 0 | 0 |
| E03-P35 | 363 | 4.00× | 4.05× | 2.02% | 4.05% | 8.10% | 0 | 0 |
| E03U-P35 | 373 | 3.00× | 3.01× | 1.51% | 3.01% | 6.03% | 0 | 0 |
| E03Q-P35 | 370 | 4.00× | 4.04× | 2.02% | 4.04% | 8.07% | 0 | 0 |
| E03R-P35 | 370 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |

Warnings count minute opens where stressed equity is at or below 20% of margin held at the time, including nonpositive marks. Consecutive minutes can involve the same tickets. We calculate margin at 1:500 on the entry quote.

## Entry checks

| Strategy | Proposals | ATR | Volatility | Trend | Range | Reversal |
|---|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| G15D4U-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| G15D4Q-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| G15D4R-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| E02-P35 | 1279 | 3 | 15 | 0 | 115 | 0 |
| E02U-P35 | 1279 | 3 | 15 | 0 | 115 | 0 |
| E02Q-P35 | 1279 | 3 | 15 | 0 | 115 | 0 |
| E02R-P35 | 1279 | 3 | 15 | 0 | 115 | 0 |
| E03-P35 | 1279 | 3 | 15 | 0 | 0 | 18 |
| E03U-P35 | 1279 | 3 | 15 | 0 | 0 | 18 |
| E03Q-P35 | 1279 | 3 | 15 | 0 | 0 | 18 |
| E03R-P35 | 1279 | 3 | 15 | 0 | 0 | 18 |

The table counts the first applicable rejection. Other execution and portfolio checks can still block an order. We compared both trade directions on every candidate minute with a separate reconstruction from completed M1 candles. We also removed all prices from July onward and reran all twelve accounts. Earlier proposals, filter inputs, fills and trailing stop changes matched the full archive.

## Size limits and trailing stops

| Strategy | Reduced | Unchanged | Restored | Cap constrained | Trades tightened | Stop changes |
|---|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 0 | 371 | 0 | 362 | 91 | 289 |
| G15D4U-P35 | 378 | 0 | 0 | 367 | 91 | 282 |
| G15D4Q-P35 | 288 | 90 | 0 | 369 | 94 | 301 |
| G15D4R-P35 | 287 | 71 | 18 | 367 | 92 | 288 |
| E02-P35 | 0 | 338 | 0 | 330 | 87 | 267 |
| E02U-P35 | 353 | 0 | 0 | 342 | 88 | 268 |
| E02Q-P35 | 262 | 88 | 0 | 341 | 89 | 271 |
| E02R-P35 | 262 | 72 | 18 | 343 | 90 | 272 |
| E03-P35 | 0 | 363 | 0 | 355 | 88 | 270 |
| E03U-P35 | 373 | 0 | 0 | 362 | 90 | 275 |
| E03Q-P35 | 285 | 85 | 0 | 361 | 92 | 280 |
| E03R-P35 | 284 | 69 | 17 | 361 | 92 | 281 |

The first three counts compare the factor applied on each fill with the parent rule at the same account state. The actual parent replay can take different trades. A restored order raises the ceiling from 2× to 3× after a confirmation cut alone. A cap constrains size when it reduces the risk-based quantity before lot rounding.

At submission the gross multiple divides total ask value including the new order by the smaller of equity and balance. While held it divides current bid value by net liquidation equity. Changes in price and costs can lift it above the original cap.

All models permit trailing on every entry. A single position can have multiple stop changes. A tightened stop may still be crossed in a jump.

## Method and limits

The candle replay covers 231 archived MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000. We check the entire book immediately after opening fills, exits and stop changes, before each minute’s high and low. A fresh copy takes each jump. Bid falls for buys and rises for sells, rounded outward to cents. The ask stays $0.22 higher. Both equity marks use the executable side and include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. There is no assumed execution at a skipped stop price.

We independently checked quality scores and size factors on both sides of each proposal at $0.49 and $0.86 total cost per ounce. With a $1,000 prior peak, we tested sizing bases of $1,000, $960 and $960.01 to include the exact 4% drawdown threshold. The gap results use the base-cost portfolios only.

We reconstructed confirmation, volatility and account reductions from completed candles and the pre-order account. We checked proposals, initial brackets, daily and combined risk, order sizes, open quantities and individual stop changes. Three control ledgers and nine control gap tests matched the earlier entry study.

These hypothetical losses measure sensitivity to a jump at the observed exposures. They do not estimate event probabilities, realized drawdown or broker liquidation. A larger jump, a wider spread or a delayed exit could increase losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_qualitysize_gaps.py`.
