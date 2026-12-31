# J18 reversal and breakout study | Sudden price gaps

We tested each strategy by moving the price against all open trades at once. Each percentage below is the largest immediate loss divided by equity just before the move. The study threshold for a 2% price jump is 10% of equity.

| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| J18-P35 | 325 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| F48-P35 | 324 | 4.80× | 4.89× | 2.45% | 4.89% | 9.79% | 0 | 0 |
| A120-P35 | 353 | 12.00× | 12.38× | 6.19% | 12.38% | 24.76% | 0 | 0 |
| F120-P35 | 266 | 12.00× | 12.21× | 6.11% | 12.22% | 24.43% | 0 | 0 |
| C04-P35 | 351 | 4.00× | 4.05× | 2.03% | 4.05% | 8.10% | 0 | 0 |
| T48-P35 | 355 | 4.80× | 4.87× | 2.44% | 4.87% | 9.74% | 0 | 0 |
| T120-P35 | 358 | 12.00× | 12.21× | 6.11% | 12.21% | 24.42% | 0 | 0 |

Warnings count minute opens when stressed equity reaches or falls below 20% of held margin, including nonpositive marks. Consecutive minutes can involve the same trades.

## How often the ceiling rose

| Strategy | 2× cap | 4× cap | Higher cap | Actual exposure over 4× | Orders constrained by cap | Stop changes |
|---|---:|---:|---:|---:|---:|---:|
| C04-P35 | 124 | 227 | 0 | 0 | 347 of 351 | 242 |
| T48-P35 | 102 | 173 | 80 | 76 | 346 of 355 | 247 |
| T120-P35 | 225 | 95 | 38 | 37 | 340 of 358 | 238 |

C04 can reduce the limit to 2× and otherwise allows 4×. T48 and T120 can also raise that ceiling to 4.8× and 12× respectively. The first three counts reflect the ceiling on each fill. A limit constrains an order if it reduces the risk-based quantity before rounding down to 0.01 lots.

At submission, exposure divides the ask value of all open lots including the new order by the smaller of balance and equity. The held multiple divides current bid value by net liquidation equity. Prices and costs can lift that multiple after entry.

## Decision checks

| Strategy | Reduced | Ordinary | Spike | Reversal | Breakout |
|---|---:|---:|---:|---:|---:|
| C04-P35 | 124 | 158 | 2 | 0 | 67 |
| T48-P35 | 102 | 173 | 1 | 0 | 79 |
| T120-P35 | 225 | 95 | 1 | 0 | 37 |

Counts show the decision saved for each fill. A risk reduction takes priority over any pattern. C04 records matching patterns while keeping the ordinary ceiling. We reconstructed the decision on both sides at each proposed entry from earlier candles, including the 4% drawdown boundary. Each fill also received a separate check using its account balance, marked equity and actual prior holdings.

## Method and checks

The base candle replay covers 231 MT5 sessions from February 2 to December 22, 2026. Each account starts with $1,000 and uses 1:500 modeled leverage. After opening fills, stop changes and exits, before the minute’s high and low, we record the entire open portfolio. Each shock starts with a separate copy. The bid jumps down for buys or up for sells, rounded outward to cents. The ask stays $0.22 higher. We mark each ticket at the executable side, including $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce in both equity marks. We assume no fill at a skipped stop price.

We reconstructed closed-bar decisions, pre-order exposure and lot sizing. We checked initial brackets, live quantities, daily limits and trailing stops. The four reference ledgers and all twelve reference gap checks matched the earlier sizing study.

The results measure sensitivity to the tested jumps. They do not estimate realized drawdown, event probabilities or broker liquidation outcomes. Wider spreads, delayed execution and larger jumps could cause larger losses.

[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)

Reproduce with the private archives and `scripts/research/m1_j18turn_gaps.py`.
