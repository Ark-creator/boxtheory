# Why U04 made $3,564 in the historical gold replay

**U04 took much larger positions.** It also benefited from the particular sequence of gold prices. In 1,152 alternative 42-session price paths, its median outcome was a loss at each cost setting. No version in this comparison took $1,000 to $4,000 in 42 sessions with all positions closed.

## What the percentages and multiples mean

Every account started at $1,000 with modeled 1:500 leverage on archived MT5 XAUUSD-STDc. P35 allows a planned stop loss of up to 3.5% per trade, subject to a combined budget of 4% and a daily budget of 4%. A close stop allows a larger lot size for the same planned loss. The leverage setting determines margin requirements.

Gross exposure at entry divides the value of all open positions including the new order by the smaller of equity and balance. A 4× ceiling permits up to $4,000 of positions on a $1,000 account. U04 had no separate gross ceiling. On 227 of 241 entries it exceeded 4.8×. A [separate 2% adverse jump test](../m1-g15exit-mt5-2026-12-28/gaps/GAPS.md) produced an immediate loss as large as 108.50% of equity before any broker liquidation. This illustrates account exhaustion risk. Actual liquidation prices remain unknown.

## History from February 2 through December 22, 2026

These are simulated net profits after modeled standard costs over 231 sessions. The capped U04 variants retain U04's signals, stops, targets and risk rules. A change in lot size affects later account balances and the capacity to accept additional trades.

| Strategy | Trades | Median gross at entry | Peak gross at entry | Profit | Max equity drawdown |
|---|---:|---:|---:|---:|---:|
| U04 original | 241 | 13.03× | 53.92× | $3,564.24 | 13.41% |
| U04 at 4× | 321 | 3.98× | 4.00× | $615.55 | 8.37% |
| U04 at 4.8× | 313 | 4.78× | 4.80× | $635.55 | 9.86% |
| U04 at 8× | 281 | 7.98× | 8.00× | $1,342.42 | 10.31% |
| E03Q at 4× | 370 | 0.99× | 4.00× | $206.42 | 5.72% |
| E03Q at 4.8× | 374 | 1.19× | 4.80× | $301.51 | 6.13% |
| G15D4Q at 8× | 372 | 1.98× | 8.00× | $488.03 | 7.56% |

U04 and E03Q at 4.8× shared 222 entries at the same minute, side and price. On 196 they also exited at identical times and prices. Those trades earned $1,722.00 for U04 and $149.74 for E03Q. On November 27 both bought at $3,672.74 and sold at $3,680.10. U04 held 35.85 lots and made $261.35. E03Q held 0.21 lots and made $1.53.

For shared entries, we multiplied the difference in lots by the average of the two net profits per lot. This assigns $2,650.09 of the $3,262.74 total difference to size including compounding, or 81.2%. Exit differences account for $44.12, and trades unique to one strategy contributed $568.53. This accounting split describes the two completed runs. The capped U04 tests above show what actually changed when rerunning the accounts with different limits.

[Historical data](history.csv) · [Matched entries and profit differences](attribution.csv) · [Original U04 trades](../m1-g15exit-mt5-2026-12-28/trades.csv) · [Newer strategies](../m1-qexposure-mt5-2026-12-28/REPORT.md)

## Alternative price movements over 42 trading sessions

Each path starts a fresh account. A path passes the two-cost test if both its standard-cost and higher-cost runs end above $1,000. Worst drawdown is the largest peak-to-trough equity drop across both settings. The higher-cost simulation widens the spread and doubles modeled slippage and fees. Entry rules and position sizes can respond to costs, so the higher-cost run can sometimes earn more.

| Strategy | Median standard | Median higher costs | Profitable at both costs out of 1,152 | Worst drawdown |
|---|---:|---:|---:|---:|
| U04 original | −$5.86 | −$41.82 | 376 (32.6%) | 43.83% |
| U04 at 4× | −$1.64 | −$19.15 | 429 (37.2%) | 22.86% |
| U04 at 4.8× | +$0.94 | −$21.55 | 436 (37.8%) | 26.59% |
| U04 at 8× | +$2.17 | −$29.44 | 417 (36.2%) | 33.67% |
| E03Q at 4× | +$1.82 | +$3.54 | 514 (44.6%) | 8.63% |
| E03Q at 4.8× | +$1.22 | +$3.60 | 493 (42.8%) | 10.24% |
| G15D4Q at 8× | −$3.35 | +$3.31 | 431 (37.4%) | 13.09% |

The highest balance observed with all positions closed was $1,948.03 for original U04. Only 147 U04 paths made money in both 21-session halves at both cost levels. E03Q at 4× did so on 188 paths.

| Selected price pattern, 96 paths each | U04 median at standard costs | E03Q 4× median at standard costs |
|---|---:|---:|
| Mixed historical blocks | +$156.80 | +$9.25 |
| Jump followed by recoil | +$103.46 | +$3.90 |
| Fast whipsaw | +$59.41 | +$3.09 |
| Quiet range | −$91.58 | −$2.73 |
| Random direction | −$108.45 | −$9.23 |
| Rally followed by decline | −$110.14 | +$0.46 |

For a separate execution check, the [15-session recorded quote replay](../m1-g15exit-mt5-2026-12-28/quotes/QUOTES.md) produced +$50.91 for U04 at fixed timing. Its median fell to −$23.07 across 64 timing schedules. The same quotes were reused each time. The [NFA discussion of hypothetical results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) describes how simulations can misrepresent slippage and liquidity.

## Reproduction and limits

The two archived exposure batches contain 96 underlying sequences made from historical MT5 blocks, each transformed into 12 market conditions. These related simulations measure sensitivity. Their frequencies cannot establish real-world probabilities or how frequently any one pattern will occur. No new broker quotes were collected and no orders were submitted.

Run [m1_u04matched.py](../../../scripts/research/m1_u04matched.py) then [m1_u04matched_compare.py](../../../scripts/research/m1_u04matched_compare.py) with the existing research environment. The first replay checks U04 against its archived historical results, verifies all 1,152 price fingerprints and runs four U04 sizes at two costs. The comparison uses the archived E03Q and G15D4Q results for the exact same prices and reconciles the aggregate figures with the prior study.

[All 12 market conditions](summary.csv) · [9,216 U04 account runs](results.csv) · [First benchmark batch](../m1-qexposure-mt5-2026-12-28/results.csv) · [Second benchmark batch](../m1-qexposure-mt5-2026-12-28/previous-results.csv)
