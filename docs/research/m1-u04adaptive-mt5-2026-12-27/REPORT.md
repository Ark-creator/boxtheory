# Gold M1 | Did the adaptive rules improve U04?

[Interactive comparison](index.html) · [Plan and selection criteria](PLAN.md) · [Quote replays](quotes/QUOTES.md) · [Gap stress](gaps/GAPS.md) · [Pass and fail checks](checks.csv)

**Keep U04 as the historical benchmark and V04 as a risk-control experiment. Neither has enough evidence for real-money trading.** V04 reduced exposure to large moves and improved the typical result across the synthetic candle scenarios at every risk tier. It gave up most historical profit and lost money on the recorded quotes. The best full-period V04 setting, 3.5%, made just $9.32 on a fresh July account.

All results are offline simulations on XAUUSD-STDc. Each account starts with $1,000 at modeled 1:500 leverage. Net profit includes modeled costs. Neither the EA nor the terminal was changed.

## How V04 was selected

The [12 candidates](selection.csv) combined six changes. They used closed-minute ATR14 relative to trading cost, a range and spike filter, separate buy and sell confirmation, reduced sizing during less favorable volatility, a six-times cap on gross position value, and ATR-based trailing stops. Each kept U04’s original targets, expiry and 1% daily profit pause once flat.

V04 had the best [development score](development.csv) and earned positive net on 8 of 12 development accounts. Its worst return less drawdown was −8.82 percentage points. It requires ATR14 of at least twice estimated spread, slippage and fees combined. A buy needs bullish M5 and M15 candles. A sell needs bearish M5 and M30 candles. The trailing stop activates after a favorable move of 1.75 times the original stop distance and follows at two ATRs once it can cover exit costs. The six-times limit applies to the combined value of positions at order time. It uses the smaller of account balance and equity.

The 80 late-2025 sessions and 106 February–June 2026 sessions were used to rank candidates. The July restart, quote replays and fresh scenarios were evaluated after the selection. These historical periods informed earlier research. The new simulations reuse archived movements. There is no untouched live or demo sample.

## Past performance

The 231-session replay spans February 2 through December 22, 2026. The last two columns restart the account on July 1 and span 125 sessions. Columns overlap. Each drawdown measures the largest percentage fall from peak equity including open trades.

| Strategy | Planned risk ceiling | 2026 net | Max drawdown | Trades | July restart net | July drawdown |
|---|---:|---:|---:|---:|---:|---:|
| U04 | 2% | +$1,567.58 | 8.80% | 263 | +$658.52 | 8.79% |
| V04 | 2% | +$217.74 | 9.32% | 148 | −$22.95 | 9.30% |
| U04 | 3.5% | +$3,564.24 | 13.41% | 241 | +$1,507.67 | 12.47% |
| V04 | 3.5% | +$409.38 | 7.73% | 130 | +$9.32 | 7.71% |
| U04 | 4% | +$3,845.19 | 14.76% | 224 | +$1,734.73 | 13.29% |
| V04 | 4% | +$284.86 | 7.89% | 130 | +$3.48 | 7.88% |

At 3.5%, V04 earned $1.39 on the older 2025 sample and $396.43 on February–June 2026. On the July–December archive it finished profitable in 40 of 84 rolling 42-session windows and had a median loss of $3.97. U04 gained on all 84 and had a median profit of $398.53. Only two complete, non-overlapping periods fit in this sample. V04 made money in one of them.

[Continuous replays](history.csv) · [Trade ledger](trades.csv) · [Trailing changes](stops.csv) · [Window summary](window-summary.csv) · [All restarts](windows.csv)

## Fresh synthetic markets

Each account ran for 42 sessions. Both halves profitable means that the first 21 sessions and the next 21 each added money, with the same balance carried forward. The 12 scenarios share 64 new five-session block draws. This gives 768 matched paths per risk and cost setting. These are paired stress tests and the percentages cannot predict how often a real account will win.

| Model | Ceiling | Profitable | Both halves profitable | Median net | Higher-cost median | Median drawdown | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04 | 2% | 349 | 155 | −$10.78 | −$20.61 | 10.71% | 30.82% |
| V04 | 2% | 392 | 179 | +$0.80 | −$0.02 | 4.13% | 11.37% |
| U04 | 3.5% | 355 | 168 | −$17.85 | −$33.81 | 16.53% | 46.29% |
| V04 | 3.5% | 422 | 203 | +$6.74 | +$2.72 | 4.84% | 15.46% |
| U04 | 4% | 345 | 162 | −$28.35 | −$43.12 | 17.94% | 49.91% |
| V04 | 4% | 421 | 195 | +$6.61 | +$2.77 | 5.00% | 16.08% |

At 3.5% with standard costs, V04 earned more on 444 paired paths and had lower drawdown on 765. Its average net was +$20.15 and its median was +$6.74. Only 203 of 768 paths, or 26.4%, produced two profitable halves. Higher costs reduced that count to 163. Neither model reached $2,000 or $4,000 while flat within the 42-session scenarios.

**Performance depended on direction.** In the upward-pressure scenario, median net at 3.5% went from −$63.48 to +$13.61. During fast swings it went from +$43.37 to −$14.61. V04 gained in both halves of just 6 of 64 fast-swing paths, versus 23 for U04. Stronger confirmation missed some of the price behavior the original model handled well.

[All 12 market scenarios](summary.csv) · [Matched changes](paired.csv) · [Individual results](results.csv) · [Source draws](draws.csv)

## Execution and gap risk

On the 15 December sessions with recorded bid and ask prices, V04 lost in all 210 combinations of risk, timing and costs. These runs reuse a single market sequence. The separate test rearranged the same 15 days into 48 new, weekday-matched 42-session paths. Here are the results at 3.5%.

| Quote test | U04 | V04 |
|---|---:|---:|
| Recorded period, main timing | +$50.91 | −$42.12 |
| Profitable resampled paths, main timing | 16/48 | 2/48 |
| Median net, main timing | −$47.48 | −$64.41 |
| Median net, variable delays | −$49.68 | −$70.67 |
| Median drawdown, main timing | 18.23% | 8.23% |

The 3.5% and 4% variants failed the two quote profitability requirements. V04 at 2% also had a higher July drawdown than U04 and a slightly negative median under stressed costs. Resampled quotes preserve recorded spreads and ordering within each day but cannot represent events absent from those three weeks.

**Gap protection improved.** At 3.5%, a hypothetical 2% adverse gold jump at the worst exposed minute cost V04 12.22% of equity. U04’s uncapped modeled loss was 108.50%, enough to exhaust the account. These are independent shocks before any broker liquidation. Actual losses can exceed planned limits. All 336 V04 trailing stop updates were independently checked against the last 14 closed minute bars.

## What reduced historical profit?

The table removes one rule at a time at 3.5%. Changes can affect later entries and account sizing, so the differences cannot be added.

| Version | Full 2026 net | Full drawdown | July restart net |
|---|---:|---:|---:|
| All V04 rules | +$409.38 | 7.73% | +$9.32 |
| Without the ATR cost threshold | +$409.38 | 7.73% | +$9.32 |
| Without the range and spike filter | +$470.40 | 10.09% | +$27.73 |
| Without extra candle confirmation | +$377.26 | 11.34% | +$179.73 |
| Without the extra size reduction | +$424.81 | 8.40% | +$23.77 |
| Without the gross limit | +$461.92 | 20.72% | −$90.24 |
| Without the trailing stop | +$495.53 | 7.87% | +$62.11 |

[Single-rule removals](removals.csv) show that the position cap reduced downside substantially. The trailing stop sacrificed $86.15 for a 0.14 percentage point reduction in historical drawdown. Removing confirmation improved the July restart but hurt full-period profit and drawdown.

### Follow-up on the same paths

After reviewing the July replay, we examined three alternatives at 3.5% on the same markets and quote paths. This [additional diagnostic](DIAGNOSTIC.md) was exploratory. No version was promoted based on these results.

| Version | Median simulated net | Higher-cost median | Median quote net | Variable-delay quote median | Profitable quote paths, main timing |
|---|---:|---:|---:|---:|---:|
| V04 | +$6.74 | +$2.72 | −$64.41 | −$70.67 | 2/48 |
| U04 with only the 6× cap | +$8.44 | −$12.06 | −$37.73 | −$42.08 | 12/48 |
| V04 without extra confirmation | +$7.93 | +$6.03 | −$20.27 | −$47.93 | 17/48 |
| V04 without trailing | +$4.87 | Approximately $0 | −$57.91 | −$70.67 | 3/48 |

The extra confirmation filtered out some profitable opportunities. Removing it brought the main quote median closer to break-even. Only 8 of 48 paths gained in both halves and only 10 of 48 finished positive at variable timing. Keep the gross cap for further experiments and investigate signal quality with a longer unseen bid/ask sample before increasing exposure.

[Diagnostic totals](diagnostic-summary.csv) · [Diagnostic markets](diagnostic.csv) · [Matched quote diagnostics](diagnostic-quotes.csv)

## Methods and reproducibility

The source archive contains 231 eligible 2026 sessions. Each of the 64 new draws resamples five-session blocks with replacement, retains opening gaps and rebuilds higher-timeframe bars. The 12 scenarios vary drift, price reversals, volatility, shock response and direction. The generator uses the same transformations as the previous U04 study on new draws 281000 through 281063. The plan fixed all six changes and the selection procedure before evaluation. Each of the 768 simulated price series runs under both cost assumptions and both models at three risk settings, giving 9,216 main accounts. None reached the modeled margin stop-out threshold. The 42-session periods approximate two months.

The offline candle model uses a conservative estimate of intraminute equity drawdown and cannot know the exact ordering of high and low prices. The quote model uses archived price sequences with hypothetical delays. MetaTrader explains [separate evaluation periods](https://www.metatrader5.com/en/terminal/help/algotrading/testing) and [equity drawdown](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report). This study used the project's Python simulator.

To reproduce from the original project with its private MT5 archives and Python environment, run the following.

```powershell
python -B scripts/research/m1_u04adaptive_fit.py
python -B scripts/research/m1_u04adaptive_history.py history
python -B scripts/research/m1_u04adaptive_history.py windows
python -B scripts/research/m1_u04adaptive_markets.py
python -B scripts/research/m1_u04adaptive_quotes.py
python -B scripts/research/m1_u04adaptive_gaps.py
python -B scripts/research/m1_u04adaptive_diagnostic.py
python -B scripts/research/m1_u04adaptive_diagnostic.py --check
python -B scripts/research/m1_u04adaptive_diagnostic_quotes.py
python -B scripts/research/m1_u04adaptive_verify.py
python -B scripts/research/m1_u04adaptive_view.py
python -B -m unittest discover -s scripts/research -p "test_m1*.py"
```
