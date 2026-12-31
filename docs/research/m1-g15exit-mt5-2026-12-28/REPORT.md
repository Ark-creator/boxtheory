# Gold M1 results for G15D4 with J18 exits and higher exposure

**Keep G15D4 as the benchmark for consistency. Keep GJ4 as an experimental exit rule.** GJ4 improved historical net by $18.83 at standard costs and reduced maximum equity drawdown by 0.53 percentage points. Its advantage reversed after the July restart. G15D4 was profitable under both cost settings on 189 of 576 simulated paths, compared with 168 for GJ4. Every strategy had negative median profit at each cost level in these scenarios.

**The $4,000 target remains unsupported.** Across the seven strategies, the highest balance observed with all positions closed in the simulated 42-session tests was $1,697.55. The highest in the corresponding historical restarts was $1,713.75. Both came from U04, whose exposure could exhaust the account in a separate jump test. None of the new variants passed all eight checks. Keep live trading off.

[Interactive comparison](index.html) · [Plan fixed before testing](PLAN.md) · [Eight checks](checks.csv) · [Recorded quotes](quotes/QUOTES.md) · [Jump risk](gaps/GAPS.md)

## What we tested

Each account began with $1,000. We used archived MT5 XAUUSD-STDc candles and quotes in an offline Python replay with modeled 1:500 leverage. The study assumes one ounce per lot, lot increments of 0.01, a 3.5% maximum planned loss per order and 4% combined and daily budgets. Gross exposure measures total position value relative to the smaller of balance and equity when placing an order. Actual losses can exceed planned limits.

G15D4 filters out extremely low movement relative to costs and exceptionally high volatility. It cuts planned risk and the gross ceiling in half for each of three conditions present at entry. Those conditions are weak candle confirmation, unfavorable volatility relative to typical movement or trading costs, and a decline of at least 4% from peak balance. It can tighten stops on all trades.

GJ4 keeps these protections and the 4× ceiling. It applies J18's exit rule, retaining the original stop during sustained directional moves unless conditions qualify as a shock. All other entries remain eligible for a trailing stop after a gain of 1.75 initial risk distances. G48 keeps G15D4's exits and raises the ceiling to 4.8×. GJ48 makes both changes. J18, F48 and U04 are unchanged benchmarks.

Standard candle assumptions were a $0.22 spread, $0.10 adverse price adjustment per fill and $0.07 round-trip fee per ounce. The higher values were $0.32, $0.20 and $0.14. Costs affect which trades qualify and their size. For example, G15D4's median trade count across simulated paths fell from 63 to 36 when costs rose. This helps explain why some higher-cost runs lost less.

## Historical results

Net profit in US dollars after modeled costs. Maximum drawdown measures the decline from peak equity. The 231 sessions ran from February 2 through December 22, 2026. All seven strategies traded both directions.

| Strategy | Standard trades | Standard net | Max drawdown | Higher-cost net | Max drawdown at higher costs |
|---|---:|---:|---:|---:|---:|
| G15D4 | 371 | +310.32 | 6.12% | +243.20 | 4.92% |
| GJ4 | 374 | +329.15 | 5.59% | +252.79 | 5.20% |
| G48 | 369 | +384.07 | 6.11% | +177.39 | 6.19% |
| GJ48 | 371 | +384.29 | 5.97% | +201.71 | 5.20% |
| J18 | 325 | +621.94 | 7.03% | +400.49 | 9.46% |
| F48 | 324 | +729.64 | 8.38% | +375.80 | 9.49% |
| U04 | 241 | +3,564.24 | 13.41% | +2,171.52 | 15.82% |

Each cell below gives standard / higher-cost net in dollars. Each period starts again at $1,000. The last column shows the median of 84 overlapping 42-session restarts from July onward. Only two of those 84 fit back to back without overlap.

| Strategy | 2025, 80 sessions | Feb–Jun, 106 sessions | Jul–Dec, 125 sessions | 42-session median |
|---|---:|---:|---:|---:|
| G15D4 | −6.40 / −20.74 | +231.84 / +232.55 | +65.54 / +3.73 | +14.05 / −1.77 |
| GJ4 | −9.04 / −32.13 | +298.46 / +263.89 | +24.07 / +21.97 | +0.73 / +2.49 |
| G48 | +4.03 / −19.19 | +312.73 / +148.82 | +55.74 / +16.23 | +19.70 / −3.92 |
| GJ48 | +3.31 / −28.23 | +337.06 / +174.94 | +35.30 / +17.48 | +7.69 / +1.46 |

GJ4 made 124 buys and 250 sells, or 1.62 trades per session at standard costs. It earned money in 42 of 84 rolling periods at standard costs and 46 at higher costs. Just 16 and 27 of those periods respectively earned money in each 21-session half.

[Historical accounts](history.csv) · [Rolling results](window-summary.csv) · [All restarts](windows.csv) · [Trade ledger](trades.csv) · [Stop changes](stops.csv)

## Where the improvement came from

At 4×, GJ4 and G15D4 shared 366 entries in the full standard-cost history. Only ten changed exits, all sells. Five improved and five worsened. The March 19 and 20 trades alone contributed $27.22 at G15D4 sizes. The other eight together gave back $15.15. After the July restart, only two of the seven changed exits helped.

| Change at standard costs | Exit effect | Size effect | Trades unique to one account | Net change |
|---|---:|---:|---:|---:|
| G15D4 to GJ4 | +12.07 | −3.71 | +10.47 | +18.83 |
| G15D4 to G48 | 0.00 | +46.08 | +27.67 | +73.76 |
| G48 to GJ48 | +11.72 | −0.90 | −10.60 | +0.22 |
| G15D4 to GJ48 | +12.07 | +40.59 | +21.32 | +73.97 |
| G15D4 to GJ4, July restart | −16.17 | −8.30 | −16.99 | −41.46 |

We matched the same time, side, setup, entry price, initial stop and target. The exit effect holds the original lot size fixed. The size effect values the change in lots at the new per-lot result. Earlier exits can change later order eligibility and size. Totals use unrounded values.

An additional spread sensitivity check left the strategy settings and scores unchanged. GJ4 beat G15D4 across all ten full-period spreads but trailed it across all five standard-cost July restarts. For GJ48 versus G48 the $0.22 full-period advantage at a $0.22 spread became a $53.54 disadvantage at $0.21 and a $21.44 disadvantage at $0.23. At higher costs the combined change earned $41.48 less than G15D4 using the original $0.32 spread.

[All 50 comparisons](effects.csv) · [Changed exits](changed-trades.csv) · [Spread sensitivity](spread.csv)

## Simulated price movements over 42 sessions

Each row uses the same 576 price histories under both costs. A path counts as profitable at both costs only when each account ended above $1,000. The stricter column also requires positive net in each 21-session half at each cost, without resetting the account halfway. The final column is the largest equity drawdown seen at either cost.

| Strategy | Median net, standard / higher | Profitable at both costs | Both halves at both costs | Worst drawdown |
|---|---:|---:|---:|---:|
| G15D4 | −4.91 / −1.66 | 189 | 73 | 8.96% |
| GJ4 | −9.64 / −3.69 | 168 | 65 | 8.88% |
| G48 | −9.80 / −2.24 | 183 | 64 | 10.17% |
| GJ48 | −12.55 / −6.21 | 161 | 61 | 10.17% |
| J18 | −12.98 / −28.04 | 165 | 62 | 19.54% |
| F48 | −14.36 / −32.16 | 170 | 66 | 22.05% |
| U04 | −38.33 / −58.05 | 158 | 56 | 40.79% |

We sampled 32 sequences of five-session blocks from the 2026 archive and 16 pairs of nonoverlapping 21-session blocks from July onward. Each of these 48 sequences generated 12 related conditions, including upward and downward pressure, reversals, ranges, whipsaws, jumps and randomized direction. This produced 384 short-block and 192 long-block paths. The 576 paths have distinct price fingerprints. They share underlying data and the choice of conditions affects rankings. Counts measure performance in this test suite only. They cannot tell us the probability of earning money in the future.

G15D4 had 131 and 58 profitable paths at both costs in the short- and long-block designs respectively. GJ4 had 120 and 48. G15D4 had a positive median at both costs in only one of twelve short-block conditions and four of twelve long-block conditions. Fast whipsaws were the sole condition where its median was positive across both designs and costs. Under sustained downward pressure in long blocks, G15D4 lost a median $28.43 at standard costs and $22.69 at higher costs. U04 led the long-block count with 68, yet its worst drawdown there was 35.83%.

[Results by cost](matched-costs.csv) · [Market conditions](summary.csv) · [Coverage](coverage.csv) · [Pairwise comparisons](paired.csv) · [Price histories and fingerprints](prices.csv) · [All 8,064 account results](results.csv)

## Execution and loss limits

On 6,416,280 saved bid/ask quotes from December 4–24, each new strategy lost money in all 130 replays. These repeats used the same 15 sessions, one fixed timing and 64 variable delays at each cost. At the main timing, G15D4 earned −$12.06, GJ4 −$11.93, G48 −$14.60 and GJ48 −$14.45. The only changed exit in either direct comparison was the December 22 sell at 17:53. Raising exposure increased drawdown in all 130 replays for each exit rule.

A separate test moved gold 2% against positions at every exposed minute open, with no assumed fill at a skipped stop. The largest immediate equity hits were 8.06% for G15D4, 8.05% for GJ4, 9.75% for G48 and 9.71% for GJ48. U04 reached 53.92× gross exposure at submission, and the worst uncapped shock loss reached 108.50% of pre-jump equity. This indicates possible account exhaustion. Actual broker liquidation and any negative balance protection were outside this test.

Prices can change between submission and execution, as explained in the [MetaTrader testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing). The [NFA discussion of hypothetical results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) explains how hindsight and imperfect modeling of liquidity and slippage limit such comparisons.

## Decision and verification

GJ4 passed four of eight checks, G48 two and GJ48 three. GJ4 met the full-period profit, full-period drawdown, rolling median and jump criteria. It missed the July, recorded quote, all-condition and paired profitability criteria. None earned promotion.

Leave the existing demo comparison unchanged. J18, J12D1, G15D4 and K03 remain the four strategies to evaluate after 21 and 42 eligible sessions. No eligible new demo sessions were available on December 28. The historical periods overlap, past strategy design used this archive, and recorded quotes overlap the candle dates. Freshly generated scenarios cannot substitute for new observations. All work stayed offline. No broker account was accessed or traded.

The checks covered 56 historical accounts, 1,176 rolling accounts, 8,064 simulated accounts and 910 recorded-quote accounts. We recomputed profits from saved fills, checked order limits and stop movements, and matched controls to prior studies. For 24 selected price paths, all seven strategies at both costs reproduced the first 21 sessions when the remaining prices were removed. The M1 test suite passed 462 tests.

The results archive contains the comparison page, notes and data tables. To reproduce the work in the original workspace with the private data, use the Python scripts in `scripts/research` starting with `m1_g15exit_`. Run `history`, `markets`, `quotes` and `gaps` first, then `spread`, `effects`, `verify` and `view`. The private MT5 quote archive is excluded from the results package.
