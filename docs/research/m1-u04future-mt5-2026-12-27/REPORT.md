# Can U04 stay profitable for two months?

[Interactive scenario explorer](index.html) · [Original test design](PLAN.md) · [Timing and quote tests](quotes/QUOTES.md) · [Volatility follow-up](FOLLOWUP.md)

**U04 missed the consistency goal.** At 4% maximum planned trade risk, 337 of 768 simulations finished above $1,000. Only 148 made money in each 21-session half. Raising the ceiling from 2% to 4% added one such path, while the number reaching 20% equity drawdown rose from 33 to 316.

All runs used U04’s original rules on synthetic XAUUSD-STDc price paths, without a new position cap. Accounts started at $1,000 with 1:500 modeled leverage. Net profit includes modeled trading costs. Nothing was traded live.

## Main test | 768 paired price paths

Each scenario starts from the same 64 new draws of five-session blocks of archived MT5 prices. Twelve transformations produce 768 paths. Each lasts 42 sessions, approximately two trading months. Both halves must show strictly positive net profit on the same continuous account to pass the consistency check.

| Max risk | Positive at end | Both halves positive | Average net | Median net | 5th percentile net | Median equity drawdown | Worst drawdown | Drawdown ≥20% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2% | 340 | 147 | −$4.05 | −$16.08 | −$168.34 | 10.78% | 41.61% | 33 |
| 3.5% | 334 | 147 | −$2.32 | −$24.69 | −$240.60 | 16.81% | 40.89% | 226 |
| 4% | 337 | 148 | −$6.00 | −$28.37 | −$268.60 | 18.31% | 42.61% | 316 |

The original 2% profile keeps 3% combined and daily loss budgets. The two higher profiles scale all sizing tiers and raise those budgets to 4%. These are planned limits. An adverse opening gap can cross a stop. In path 82, a short position in the 2% profile risked $18.63 on $932.03 of sizing equity. A simulated upward jump led to a $260.13 loss on that ticket. The examples illustrate the effect of a skipped stop without estimating how often such jumps occur.

### Which price patterns mattered most?

Each row covers 64 paths at 4% risk. The pressure and reversal labels describe the change applied to historical returns. Realized directions vary. The mixed group simply joins historical blocks, preserving relative moves.

| Price pattern | Positive at end | Both halves positive | Median net | Median net with higher costs |
|---|---:|---:|---:|---:|
| Mixed blocks | 41 | 18 | +$58.85 | −$1.77 |
| Upward pressure | 18 | 8 | −$101.02 | −$154.51 |
| Downward pressure | 38 | 13 | +$48.88 | −$25.14 |
| Rally then decline | 10 | 3 | −$106.90 | −$115.74 |
| Decline then rally | 22 | 5 | −$76.83 | −$92.20 |
| Quiet range | 13 | 5 | −$117.51 | −$53.40 |
| Fast whipsaw | 41 | 26 | +$88.80 | +$48.36 |
| Alternating volatility | 31 | 11 | −$12.86 | −$10.12 |
| Jump and recoil | 40 | 17 | +$18.59 | −$41.72 |
| Jump and continuation | 44 | 20 | +$43.66 | −$68.97 |
| Quiet then breakout | 28 | 16 | −$14.00 | −$36.22 |
| Random direction | 11 | 6 | −$152.02 | −$147.57 |

The fast whipsaw scenario was the only one with positive median net under **both cost assumptions at all three risk settings**. Every other scenario lost money at the median in at least one comparison. Scenario selection used hindsight. A trader would need a way to recognize favorable conditions before entry.

### Execution costs and recorded quotes

The base candle test assumes a $0.22 spread, $0.10 adverse slippage per fill and $0.07 round-trip fee per ounce. The stress test uses a $0.32 spread and doubles both slippage and fees. Trades can change when quotes change. Higher costs sometimes skip signals or change later sizing, so results do not fall by a fixed amount.

| Risk | Higher-cost median | Profitable at higher costs | Both halves profitable at both costs | Main quote median | Variable-delay quote median |
|---|---:|---:|---:|---:|---:|
| 2% | −$30.14 | 270/768 | 75/768 | −$49.21 | −$67.98 |
| 3.5% | −$42.43 | 284/768 | 74/768 | −$55.41 | −$58.61 |
| 4% | −$54.24 | 281/768 | 69/768 | −$59.36 | −$71.09 |

The [separate quote test](quotes/QUOTES.md) built 48 new price paths from 15 December MT5 sessions. It retained recorded bid/ask spreads and quote intervals. At 4%, 18 paths finished positive and nine gained in both halves at the main timing. Only eight had two profitable halves under both timing assumptions. This sample shares source days and is too short to validate live trading.

## Follow-up | Do larger moves or faster reversals help?

After reviewing the main results, we tested 384 additional paths using 64 different draws. Each draw gets six transformations. The table shows 4% results. The second column leaves the sampled directions intact. The reversal cases subtract the previous 240 or 35 minutes’ mean log return at each close.

| Size of sampled moves | Median net without forced reversals | Slower reversals | Faster reversals |
|---|---:|---:|---:|
| 55% | −$41.00 | −$106.87 | −$117.27 |
| 145% | +$162.77 | +$22.85 | +$36.59 |

The larger moves produced higher median net for every risk level and cost setting in all three comparisons. At 4% and standard costs, larger moves without imposed reversals finished positive in 45 of 64 draws. Only 24 earned profits in both halves. At 3.5%, the same paths produced a $157.49 median, with 48 positive finishes and 29 profitable in both halves.

Scaling all prices' relative movements while holding dollar costs fixed can make trading costs small relative to the moves. This result motivates a new test using the ratio of recently observed volatility to trading costs, measured before each entry. The follow-up does not show that the market will stay volatile or that a filter will improve live returns.

**No trial reached $2,000 or $4,000 while flat.** The best ending balance in the main test was $1,866.01. The best flat balance in the follow-up was $1,918.26. These are sample extremes. The unmodified strategy remains a research candidate.

## Interpretation and verification

The two scenario sets share the original 231-session MT5 candle archive used in strategy research. Transformations, risk tiers and cost settings reuse price movements. The number of paths reflects the test design. A 43.9% positive share at 4% is not a forecast of the chance of winning. These are hypothetical replays with no new demonstration account data.

We verified six archived candle controls and six flat-market controls. For the first draw of every main scenario, rebuilding the first 21 sessions without the later price data preserved trades at each risk and cost setting. We reconciled all 4,608 main accounts, 2,304 follow-up accounts and 288 quote accounts. No simulation reached the modeled margin stop-out threshold.

The offline candle model measures the peak-to-trough decline in equity including open trades. It allows favorable then adverse extremes within a minute, bounded by the brackets after the opening quote. This can overstate intraminute drawdown. Real fills and gaps inside a minute are unknown. MetaTrader describes [relative equity drawdown](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report) and [execution delay testing](https://www.metatrader5.com/en/terminal/help/algotrading/testing).

[Main summary](summary.csv) · [Matched costs](cost-pairs.csv) · [All main results](results.csv) · [Gold and daily balances](daily.csv) · [Draws](draws.csv) · [Controls](controls.csv) · [Follow-up summary](followup-summary.csv) · [Follow-up accounts](followup.csv)

To reproduce with the project Python environment and original private archives, run these commands from the repository root.

```powershell
python -B scripts/research/m1_u04future.py --controls
python -B scripts/research/m1_u04future.py --workers 9
python -B scripts/research/m1_u04future_results.py
python -B scripts/research/m1_u04future_quotes.py
python -B scripts/research/m1_u04future_follow.py
python -B scripts/research/m1_u04future_view.py
python -B -m unittest discover -s scripts/research -p "test_m1*.py"
```
