# Higher position limits and sudden gold price gaps

We moved gold against all positions at each exposed minute open. Each gap column shows the largest immediate loss as a share of equity just before the move. The study limit is a loss of 10% of equity in the 2% price jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| G15D4Q-P35 | 378 | 4.00× | 4.03× | 2.02% | 4.03% | 8.07% | 0 | 0 |
| G15D4QX48-P35 | 379 | 4.80× | 4.86× | 2.43% | 4.86% | 9.72% | 0 | 0 |
| G15D4QX60-P35 | 373 | 6.00× | 6.10× | 3.05% | 6.10% | 12.21% | 969 | 0 |
| G15D4QX80-P35 | 372 | 8.00× | 8.15× | 4.08% | 8.15% | 16.31% | 950 | 0 |
| G15D4QC48-P35 | 374 | 4.80× | 4.87× | 2.44% | 4.87% | 9.74% | 0 | 0 |
| E03Q-P35 | 370 | 4.00× | 4.04× | 2.02% | 4.04% | 8.07% | 0 | 0 |
| E03QX48-P35 | 374 | 4.80× | 4.86× | 2.43% | 4.86% | 9.72% | 0 | 0 |
| E03QX60-P35 | 366 | 6.00× | 6.10× | 3.05% | 6.10% | 12.19% | 1126 | 0 |
| E03QX80-P35 | 362 | 8.00× | 8.15× | 4.08% | 8.15% | 16.31% | 1075 | 0 |
| E03QC48-P35 | 363 | 4.80× | 4.86× | 2.43% | 4.86% | 9.73% | 0 | 0 |
| E02-P35 | 338 | 4.00× | 4.05× | 2.02% | 4.05% | 8.09% | 0 | 0 |
| E02X48-P35 | 345 | 4.80× | 4.86× | 2.43% | 4.86% | 9.72% | 0 | 0 |
| E02X60-P35 | 342 | 6.00× | 6.10× | 3.05% | 6.10% | 12.20% | 1338 | 0 |
| E02X80-P35 | 318 | 8.00× | 8.18× | 4.09% | 8.18% | 16.35% | 1373 | 0 |
| E02C48-P35 | 325 | 4.80× | 4.87× | 2.43% | 4.87% | 9.73% | 0 | 0 |

The last two columns count exposed minutes in the 2% shock where more than 10% of equity was lost or where the stressed equity mark was nonpositive. Adjacent minutes may involve the same positions. Repeated shocks on a position are separate tests.

Across all rows 0 observations reached or fell below the warning threshold of 20% of margin held. Margin uses 1:500 leverage on entry quotes.

## What changed at entry

| Strategy | Above original cap | Actually over 4× | C48 limited | Existing lots | Size limited by cap | Stop changes |
|---|---:|---:|---:|---:|---:|---:|
| G15D4Q-P35 | 0 | 0 | 0 | 12 | 369 | 301 |
| G15D4QX48-P35 | 369 | 52 | 0 | 13 | 360 | 298 |
| G15D4QX60-P35 | 363 | 49 | 0 | 14 | 336 | 283 |
| G15D4QX80-P35 | 362 | 48 | 0 | 21 | 288 | 297 |
| G15D4QC48-P35 | 364 | 49 | 53 | 15 | 300 | 302 |
| E03Q-P35 | 0 | 0 | 0 | 10 | 361 | 280 |
| E03QX48-P35 | 365 | 48 | 0 | 16 | 356 | 291 |
| E03QX60-P35 | 357 | 51 | 0 | 15 | 329 | 278 |
| E03QX80-P35 | 353 | 51 | 0 | 19 | 278 | 290 |
| E03QC48-P35 | 355 | 56 | 59 | 17 | 294 | 276 |
| E02-P35 | 0 | 0 | 0 | 12 | 330 | 267 |
| E02X48-P35 | 335 | 70 | 0 | 12 | 327 | 260 |
| E02X60-P35 | 332 | 65 | 0 | 14 | 302 | 265 |
| E02X80-P35 | 309 | 68 | 0 | 15 | 240 | 246 |
| E02C48-P35 | 316 | 75 | 80 | 14 | 267 | 260 |

The first count records fills that exceeded four times the sizing factor at that account state. The second counts those above 4× in absolute terms. The C48 column counts orders for which 8 times the sizing factor exceeded 4.8. The existing lots column counts fills placed while another position was open. A cap constrains size when it reduces the risk-based quantity before lot rounding.

A 50% sizing factor allows up to 2.4× for X48, 4× for X80 and 4× for C48. At full size C48 and X48 both permit up to 4.8×. The stop risk budget stays unchanged.

At submission the gross multiple divides total ask value including the new order by the smaller of equity and balance. While held it divides current bid value by net liquidation equity. Changes in price and costs can lift it above the original cap.

All models permit trailing on every entry. A single position can have multiple stop changes. A tightened stop may still be crossed in a jump.

## Method and limits

The candle replay covers 231 archived MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000. We check the entire book immediately after opening fills, exits and stop changes, before each minute’s high and low. A fresh copy takes each jump. Bid falls for buys and rises for sells, rounded outward to cents. The ask stays $0.22 higher. Both equity marks use the executable side and include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. There is no assumed execution at a skipped stop price.

We independently checked quality scores and size factors on both sides of each proposal at $0.49 and $0.86 total cost per ounce. With a $1,000 prior peak, we tested sizing bases of $1,000, $960 and $960.01 to include the exact 4% drawdown threshold. The gap results use the base-cost portfolios only.

We removed July and later prices and reran all fifteen accounts. Earlier proposals, rejections, fills and trailing stops were unchanged. We reconstructed sizing from completed candles and the pre-order account. We checked proposals, initial brackets, daily and combined risk, order sizes, open quantities and individual stop changes. Three control ledgers and nine control gap tests matched the earlier sizing study.

These hypothetical losses measure sensitivity to a jump at the observed exposures. They do not estimate event probabilities, realized drawdown or broker liquidation. A larger jump, a wider spread or a delayed exit could increase losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_qexposure_gaps.py`.
