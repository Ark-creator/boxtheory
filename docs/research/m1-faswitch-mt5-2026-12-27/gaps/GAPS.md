# Exposure and sudden price gaps for the F120 and A120 switch

We moved gold against all positions at each exposed minute open. Each gap column shows the largest immediate loss as a share of equity just before the move. The study limit is a loss of 10% of equity in the 2% price jump.

| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F120-P35 | 266 | 12.00× | 12.21× | 6.11% | 12.22% | 24.43% | 0 | 0 |
| A120-P35 | 353 | 12.00× | 12.38× | 6.19% | 12.38% | 24.76% | 0 | 0 |
| J18-P35 | 325 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| M12-P35 | 437 | 12.00× | 12.07× | 6.04% | 12.08% | 24.15% | 0 | 0 |
| M48-P35 | 413 | 4.80× | 4.85× | 2.43% | 4.85% | 9.70% | 0 | 0 |
| D1-P35 | 371 | 12.00× | 12.17× | 6.09% | 12.17% | 24.34% | 0 | 0 |
| D2-P35 | 431 | 12.00× | 12.16× | 6.08% | 12.16% | 24.32% | 0 | 0 |
| D3-P35 | 418 | 11.99× | 12.09× | 6.05% | 12.10% | 24.19% | 0 | 0 |

Warnings count minute opens where stressed equity is at or below 20% of margin held at the time, including nonpositive marks. Consecutive minutes can involve the same tickets. We calculate margin at 1:500 on the entry quote.

## Order size and route checks

| Strategy | 2× cap | 4× cap | Higher cap | Exposure over 4× | Constrained orders | Stop changes |
|---|---:|---:|---:|---:|---:|---:|
| F120-P35 | 0 | 0 | 266 | 260 | 153 of 266 | 186 |
| A120-P35 | 221 | 51 | 81 | 78 | 315 of 353 | 236 |
| J18-P35 | 0 | 325 | 0 | 0 | 317 of 325 | 228 |
| M12-P35 | 411 | 3 | 23 | 21 | 418 of 437 | 436 |
| M48-P35 | 212 | 39 | 162 | 160 | 403 of 413 | 347 |
| D1-P35 | 291 | 18 | 62 | 61 | 340 of 371 | 382 |
| D2-P35 | 383 | 10 | 38 | 35 | 406 of 431 | 411 |
| D3-P35 | 400 | 0 | 18 | 14 | 403 of 418 | 214 |

We checked the value of all open lots including each new order at the ask, divided by the smaller of equity and balance. A cap constrains an order if it reduces its risk-based quantity before rounding down to 0.01 lots. While held, the multiple is the current bid value divided by net liquidation equity. Price changes and costs can lift it above the original cap.

| Strategy | Protected | Swing | Trend | Adaptive | Added breakout entries |
|---|---:|---:|---:|---:|---:|
| M12-P35 | 402 | 5 | 13 | 17 | 125 |
| M48-P35 | 177 | 57 | 72 | 107 | 125 |
| D1-P35 | 256 | 36 | 0 | 79 | 0 |
| D2-P35 | 370 | 8 | 27 | 26 | 126 |
| D3-P35 | 396 | 3 | 10 | 9 | 119 |

The first four counts are the decisions at entry. The final count includes all new breakout trades, even those assigned to the protected route. D1 omits new entries, D2 uses adaptive size on swings and D3 uses J18 trailing on every route.

## Method and limits

The candle replay covers 231 archived MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000. We check the entire book immediately after opening fills, exits and stop changes, before each minute’s high and low. A fresh copy takes each jump. Bid falls for buys and rises for sells, rounded outward to cents. The ask stays $0.22 higher. Both equity marks use the executable side and include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. There is no assumed execution at a skipped stop price.

We reconstructed the breakout confirmations, sizing and route choices from closed candles and the pre-order account. We verified that added breakouts received no strong-signal bonus. We checked the initial brackets, daily and total risk budgets, open quantities and each trailing stop change. Three control ledgers and nine control gap tests matched the earlier sizing study.

These hypothetical losses measure sensitivity to a jump at the observed exposures. They do not estimate event probabilities, realized drawdown or broker liquidation. A larger jump, a wider spread or a delayed exit could increase losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_faswitch_gaps.py`.
