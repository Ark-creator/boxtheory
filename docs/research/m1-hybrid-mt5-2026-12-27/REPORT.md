# Can switching between swing and trend rules improve gold scalping?

[Interactive comparison](index.html) · [Plan](PLAN.md) · [Recorded quotes](quotes/QUOTES.md) · [Gap stress](gaps/GAPS.md) · [Evaluation checks](checks.csv)

**H01 is a research candidate. It failed the quote profitability test.** All accounts started at $1,000 with modeled leverage of 1:500. The study compares the original U04, the previous adaptive V04 and the new hybrid on identical prices. All dollar results include modeled costs. No live orders were sent.

## What the hybrid sees before entry

Each time U04 proposes a trade, H01 uses the last 30 completed one-minute price changes and the current trading cost to decide whether to accept it. Market labels are only used to group results after the test.

- It skips trades when the 14-bar average true range (ATR) is less than twice estimated round-trip cost or at least twice the earlier 60-minute volatility reference.
- **Swing trades** require at least ten changes in direction, a net move no larger than a quarter of the total distance traveled and ATR of at least 3.5 times cost. They keep U04’s original stop and target.
- **Trend trades** require the net move to cover at least 20% of the distance traveled in the trade direction. One bullish M5 or M15 candle confirms a buy. One bearish M5 or M30 candle confirms a sell. This branch keeps V04’s size reduction and trailing rule. The stop tightens after a favorable move of 1.75 times initial stop distance if two ATRs of spacing still cover exit costs.
- If both would qualify, the swing rule takes priority. If neither qualifies, the order is skipped. The classification is fixed at submission. Both branches share one account, one risk budget, and a cap on total gross position value of six times the smaller of balance and equity.

H01 ranked first among [12 candidates](selection.csv). We scored them using 80 eligible sessions in 2025 and 106 sessions from February through June 2026. H01 earned money in 11 of 12 [development accounts](development.csv). The median of percentage return minus maximum percentage drawdown was −0.40 percentage points. We kept the winner fixed through all subsequent tests.

## Historical candles

The main replay covers 231 eligible MT5 XAUUSD-STDc sessions from February 2 through December 22, 2026. The July restart covers 125 sessions from July 1 with fresh capital. Profits from overlapping accounts cannot be added.

| Model | Maximum planned trade risk | Full net | Max equity drawdown | Trades | July restart net | July drawdown |
|---|---:|---:|---:|---:|---:|---:|
| U04 | 3.5% | +$3,564.24 | 13.41% | 241 | +$1,507.67 | 12.47% |
| V04 | 3.5% | +$409.38 | 7.73% | 130 | +$9.32 | 7.71% |
| H01 | 2% | +$297.54 | 8.17% | 243 | +$81.89 | 6.66% |
| H01 | 3.5% | +$325.66 | 9.79% | 229 | +$71.07 | 7.50% |
| H01 | 4% | +$314.05 | 10.30% | 230 | +$66.76 | 7.72% |

The 3.5% hybrid closed 66 buys and 163 sells, averaging 0.99 trades per eligible session. In the full replay, 136 swing trades earned $182.53 and 93 trend trades earned $143.12. The July restart showed a different result. Swing trades earned $102.54 while trend trades lost $31.47. Higher costs reduced full-period profit to $146.27.

The 2% setting limited combined risk and projected daily loss to 3% each. The 3.5% and 4% settings used 4% for each of those limits. Planned percentages are ceilings. Loss streaks, volatility and the gross limit reduce sizes. At 3.5%, the worst hypothetical 2% adverse gap cost H01 12.15% of equity and V04 12.22%. For U04 the modeled loss reached 108.50%, enough to exhaust the account. These independent stress marks omit any intervening liquidation or fills. All 702 hybrid entries and 233 trailing changes across the three main accounts underwent a separate [gap and decision audit](gaps/GAPS.md).

[History](history.csv) · [Orders and exits](trades.csv) · [Trailing stop changes](stops.csv) · [Window summary](window-summary.csv) · [Rolling restarts](windows.csv)

H01 earned a profit in 80 of 84 July–December rolling 42-session periods at 2% risk, with median net +$46.97. At 3.5%, 69 periods were positive and the median was +$37.42. Consecutive periods overlap heavily. Only two complete non-overlapping periods fit in these 125 sessions.

## Simulated gold markets

The 768 simulated paths combine 64 fresh block draws with 12 different price transformations. Each account runs for 42 sessions. A consistent path earned positive net in the first and second 21-session periods of one continuous account. Each cost and risk setting used the same prices as the benchmarks.

| Strategy | Ceiling | Finished profitable | Both halves profitable | Median net | Higher-cost median net | Median drawdown | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04 | 3.5% | 354 | 166 | −$23.42 | −$41.27 | 16.62% | 48.43% |
| V04 | 3.5% | 426 | 243 | +$8.66 | +$5.23 | 4.93% | 17.40% |
| H01 | 2% | 362 | 175 | −$4.75 | +$4.46 | 5.96% | 20.33% |
| H01 | 3.5% | 395 | 183 | +$2.36 | +$11.37 | 7.04% | 20.76% |
| H01 | 4% | 388 | 179 | +$2.22 | +$12.05 | 7.52% | 22.40% |

At 3.5%, H01 delivered higher profit and lower drawdown together on 440 paths against U04, and on only 104 paths against V04. At standard costs it fell short of V04 on consistency at every risk setting. On the higher-cost test, 228 of 768 paths had two profitable halves for H01 at 3.5%, compared with 199 for V04 and 115 for U04.

**Why did the higher-cost scenario sometimes improve the result?** Higher costs raise the ATR threshold that a trade must clear. At 3.5%, the median number of trades fell from 36 to 17. The average number of swing entries fell from 16.62 to 4.83. The test changes the entries taken, so a better result does not imply that paying more is advantageous. In the historical replay, higher costs reduced H01’s profit at all three tiers.

**The patterns were uneven.** H01 at 3.5% earned a median $37.27 in quiet-then-breakout markets, $30.51 in fast swings and $27.67 in alternating volatility. It lost a median $40.59 in random directions and $13.25 on jumps followed by recoil. In fast swings the swing branch averaged +$52.33 per path and trend trades averaged −$7.19. Across all standard-cost scenarios the swing branch averaged −$7.96 and the trend branch +$17.41.

**No main trial reached $4,000 within 42 sessions.** H01’s best ending balance was $1,546.01 at 4%. The 3.5% hybrid finished positive on 51.4% of the paths but earned money in both halves on only 23.8%. These frequencies describe a deliberately varied set of scenarios. They do not predict the probability of future profit.

[Market summary](summary.csv) · [Paired outcomes](paired.csv) · [All 13,824 main accounts](results.csv) · [Branch contributions](contributions.csv) · [Source draws](draws.csv)

## Recorded bid and ask prices

H01 lost money at all 210 risk and timing combinations on the same 15 recorded MT5 sessions, December 4–24, 2026. The 48 new resampled paths retain intraday price changes, spreads and quote intervals while rearranging those sessions. They probe execution sensitivity on a short source period. Prices in this smaller sample differ from the synthetic candle markets, so the performance difference cannot be attributed to execution delay alone.

| 3.5% ceiling | U04 | V04 | H01 |
|---|---:|---:|---:|
| Historical net at main timing | +$50.91 | −$42.12 | −$37.48 |
| Profitable quote paths | 19/48 | 1/48 | 3/48 |
| Positive in both halves | 5/48 | 0/48 | 1/48 |
| Median net at main timing | −$24.56 | −$68.51 | −$69.69 |
| Median net with variable delays | −$60.99 | −$75.65 | −$82.01 |
| Median equity drawdown at main timing | 19.45% | 8.72% | 10.16% |

At 3.5% on the main quote paths, trend trades averaged −$65.22 per account and swing trades averaged −$6.71. The trend branch was profitable on just 2 of 48 paths. This reverses the pattern across the broader simulated candle tests.

## Is either branch better on its own?

At 3.5%, we replayed the same accounts with one branch disabled or with trailing changed. Disabling a branch skips its orders. Other trade sizes and entries can change as the account evolves, so the standalone results differ from the contribution of those trades inside H01.

| Configuration | Full 2026 net | July restart net | Simulated candle median | Both halves profitable | Quote median | Variable-delay quote median |
|---|---:|---:|---:|---:|---:|---:|
| H01, trailing on trends | +$325.66 | +$71.07 | +$2.36 | 183/768 | −$69.69 | −$82.01 |
| Trend trades only | +$268.46 | −$27.42 | +$7.98 | 214/768 | −$61.06 | −$74.05 |
| Swing trades only | +$240.86 | +$106.84 | −$8.83 | 141/768 | −$13.22 | −$11.17 |
| Trail all trades | +$427.17 | +$65.78 | +$0.50 | 192/768 | −$55.23 | −$62.06 |
| No trailing | +$306.08 | +$58.63 | −$5.00 | 170/768 | −$67.73 | −$78.03 |

The swing-only test gained on 22 of 48 main quote paths. With variable timing that fell to 18 of 48. Trailing every trade earned the most on the full historical replay, but gained on just 4 of 48 main quote paths. No diagnostic had a positive median on both the candle simulations and the recorded-quote paths.

[Historical diagnostics](removals.csv) · [Scenario totals](diagnostic-summary.csv) · [Scenario accounts](diagnostic.csv) · [Quote totals](diagnostic-quote-summary.csv) · [Quote accounts](diagnostic-quotes.csv)

## Conclusion and limits

Keep the 6× gross limit for further research. The switch improved some results relative to U04 while falling short of V04’s two-period consistency in the standard-cost scenario set. All three hybrid tiers failed both quote profitability requirements. Increasing exposure is unsupported. A longer, previously unseen demo bid/ask archive covering several market conditions would be more informative than selecting another rule on the same December sample.

The same 231-session historical source underlies the synthetic markets. Draws 291000–291063 resample five-session blocks and preserve relative moves and opening gaps. Synthetic changes include drift, reversal, jumps, volatility scaling and mean reversion. The July period was excluded from this selection but appeared in earlier studies. New paths are dependent and do not constitute fresh broker performance.

Standard candle costs use $0.22 spread, $0.10 adverse slippage per fill and $0.07 per ounce round trip. Higher costs use $0.32, $0.20 and $0.14 respectively. The quote replay uses recorded bid/ask spreads with fixed or variable execution delays. Equity drawdown includes open positions and uses conservative assumptions for intraminute extremes on candles. See MetaTrader’s description of [testing on separate periods](https://www.metatrader5.com/en/terminal/help/algotrading/testing) and [relative equity drawdown](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report). This study uses the project’s offline simulator.

## Reproduction

Use the project Python environment and private archives. The dashboard, report and CSVs work offline.

```powershell
python -B scripts/research/m1_hybrid_fit.py
python -B scripts/research/m1_hybrid_history.py history
python -B scripts/research/m1_hybrid_history.py windows
python -B scripts/research/m1_hybrid_markets.py
python -B scripts/research/m1_hybrid_quotes.py
python -B scripts/research/m1_hybrid_gaps.py
python -B scripts/research/m1_hybrid_diagnostic_quotes.py
python -B scripts/research/m1_hybrid_diagnostic_quotes.py --check
python -B scripts/research/m1_hybrid_verify.py
python -B scripts/research/m1_hybrid_view.py
python -B -m unittest discover -s scripts/research -p "test_m1*.py"
```
