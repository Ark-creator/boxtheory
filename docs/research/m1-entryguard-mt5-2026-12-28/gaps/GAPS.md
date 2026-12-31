# Entry filters and exposure to sudden price gaps

We moved gold against all positions at each exposed minute open. Each gap column shows the largest immediate loss as a share of equity just before the move. The study limit is a loss of 10% of equity in the 2% price jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 371 | 4.00× | 4.03× | 2.02% | 4.03% | 8.06% | 0 | 0 |
| GJ4-P35 | 374 | 4.00× | 4.02× | 2.01% | 4.02% | 8.05% | 0 | 0 |
| E01-P35 | 336 | 4.00× | 4.06× | 2.03% | 4.06% | 8.11% | 0 | 0 |
| E02-P35 | 338 | 4.00× | 4.05× | 2.02% | 4.05% | 8.09% | 0 | 0 |
| E03-P35 | 363 | 4.00× | 4.05× | 2.02% | 4.05% | 8.10% | 0 | 0 |
| E04-P35 | 301 | 4.00× | 4.06× | 2.03% | 4.06% | 8.13% | 0 | 0 |
| E05-P35 | 304 | 4.00× | 4.05× | 2.02% | 4.05% | 8.09% | 0 | 0 |

Warnings count minute opens where stressed equity is at or below 20% of margin held at the time, including nonpositive marks. Consecutive minutes can involve the same tickets. We calculate margin at 1:500 on the entry quote.

## Entry checks

| Strategy | Proposals | ATR | Volatility | Trend | Range | Reversal |
|---|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| GJ4-P35 | 1279 | 3 | 15 | 0 | 0 | 0 |
| E01-P35 | 1279 | 3 | 15 | 115 | 0 | 0 |
| E02-P35 | 1279 | 3 | 15 | 0 | 115 | 0 |
| E03-P35 | 1279 | 3 | 15 | 0 | 0 | 18 |
| E04-P35 | 1279 | 3 | 15 | 115 | 115 | 15 |
| E05-P35 | 1279 | 3 | 15 | 115 | 115 | 15 |

The table counts the first applicable rejection. Other execution and portfolio checks can still block an order. We compared both trade directions on every candidate minute with a separate reconstruction from completed M1 candles. We also removed all prices from July onward and reran all seven accounts. Earlier proposals, filter inputs, fills and trailing stop changes matched the full archive.

## Size limits and trailing stops

| Strategy | Full risk | Half | Quarter | Eighth | Trades allowed to trail | Trades tightened | Stop changes |
|---|---:|---:|---:|---:|---:|---:|---:|
| G15D4-P35 | 83 | 208 | 75 | 5 | 371 | 91 | 289 |
| GJ4-P35 | 74 | 199 | 89 | 12 | 302 | 75 | 238 |
| E01-P35 | 79 | 179 | 65 | 13 | 336 | 71 | 224 |
| E02-P35 | 95 | 195 | 46 | 2 | 338 | 87 | 267 |
| E03-P35 | 91 | 209 | 60 | 3 | 363 | 88 | 270 |
| E04-P35 | 76 | 163 | 52 | 10 | 301 | 68 | 204 |
| E05-P35 | 75 | 158 | 61 | 10 | 226 | 50 | 152 |

Each risk fraction scales the normal ticket budget and gross ceiling together. Full risk means no additional reduction under G15D4. The underlying budget still varies with signal quality and previous losses.

At submission the gross multiple divides total ask value including the new order by the smaller of equity and balance. While held it divides current bid value by net liquidation equity. Changes in price and costs can lift it above the original cap.

GJ4 and E05 keep the original stop on sustained directional moves outside shocks. All other models permit trailing on every entry. A single position can have multiple stop changes. A tightened stop may still be crossed in a jump.

## Method and limits

The candle replay covers 231 archived MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000. We check the entire book immediately after opening fills, exits and stop changes, before each minute’s high and low. A fresh copy takes each jump. Bid falls for buys and rises for sells, rounded outward to cents. The ask stays $0.22 higher. Both equity marks use the executable side and include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. There is no assumed execution at a skipped stop price.

We reconstructed confirmation, volatility and account reductions from completed candles and the pre-order account. We checked proposals, initial brackets, daily and combined risk, order sizes, open quantities and individual stop changes. Two control ledgers and six control gap tests matched the earlier exit study.

These hypothetical losses measure sensitivity to a jump at the observed exposures. They do not estimate event probabilities, realized drawdown or broker liquidation. A larger jump, a wider spread or a delayed exit could increase losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_entryguard_gaps.py`.
