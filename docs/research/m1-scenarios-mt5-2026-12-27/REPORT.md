# Gold M1 | Can $1,000 grow to $4,000 in one or two months?

**None of the simulated accounts reached $4,000 or even $2,000. Both S06 and P12 lost money in every market category on at least some paths.** Keep them as research benchmarks. The evidence does not support trading real money toward this target or raising exposure to force it.

[Explore 512 paired markets](index.html) · [Read the original plan](PLAN.md) · [See the quote timing tests](quotes/QUOTES.md)

## The goal

Turning $1,000 into $4,000 requires a 300% gain after costs. Steady compounding would require about 6.82% per session for 21 sessions or 3.36% for 42. These horizons approximate one and two trading months. The daily pause activates when flat after a gain of at least 1%. A trade can overshoot that threshold.

Each account starts at $1,000 with modeled 1:500 leverage. The same buy and sell signals, original exits, 0.50% to 2% planned risk per entry and 3% daily and combined entry budgets apply throughout. S06 carries the full loss streak. P12 carries at most one loss into the next day. All balances include modeled costs.

## Main test

Each row uses the same 512 synthetic price paths. The first 21 sessions are part of the 42-session run. Counts describe a deliberately challenging mix of scenarios. They cannot estimate the chance of earning a profit in a future month.

| Sessions | Strategy | Profitable | Median finish | Lowest finish | Highest finish | Worst equity drawdown |
|---|---|---:|---:|---:|---:|---:|
| 21 | S06 | 175/512 | $973.39 | $789.61 | $1,255.44 | 24.78% |
| 21 | P12 | 177/512 | $976.74 | $785.29 | $1,263.26 | 25.19% |
| 42 | S06 | 169/512 | $959.20 | $766.51 | $1,512.73 | 28.36% |
| 42 | P12 | 166/512 | $958.56 | $751.91 | $1,518.05 | 28.10% |

S06 finished above P12 on 304 of 512 two-month paths. Both lost on 329. The median difference on matched paths favored S06 by $3.63. In the 21-session tests, the largest flat balance reached at any minute was $1,271.40. Equity drawdown includes open positions.

| Market over 42 sessions | S06 profitable | S06 median | P12 profitable | P12 median |
|---|---:|---:|---:|---:|
| Mixed historical blocks | 40/64 | $1,030.91 | 39/64 | $1,020.48 |
| Upward drift | 11/64 | $914.69 | 9/64 | $903.71 |
| Downward drift | 14/64 | $947.93 | 19/64 | $963.73 |
| Reversal after session 21 | 15/64 | $929.36 | 14/64 | $931.49 |
| Quiet range | 9/64 | $944.44 | 9/64 | $941.56 |
| Whipsaw | 31/64 | $999.31 | 28/64 | $994.81 |
| Shock and recoil | 34/64 | $1,012.67 | 33/64 | $1,009.47 |
| Random direction | 15/64 | $941.50 | 15/64 | $943.86 |

**Costs changed the conclusion even on mixed historical blocks.** Increasing spread from $0.22 to $0.32 per ounce and doubling the $0.10 adverse fill per side and $0.07 round-trip fee reduced median balances to $974.17 for S06 and $971.59 for P12. Costs also change which trades qualify. See [scenario summaries](summary.csv), [matched comparisons](paired.csv), [accounts](paths.csv) and [daily balances](daily.csv).

## A stop that lost nearly 20%

Choose **Gap example** in the [explorer](index.html). On the first session of path 419, both accounts bought at $3,686.69 with a stop at $3,684.58. The simulated bid went from $3,685.61 at the previous close to $3,641.33 at the next open. The modeled exit at $3,641.23 produced a **$199.42 loss despite $9.99 planned risk**. The jump was deliberately introduced. Its real-world frequency is unknown.

The same source sample without injected shocks, path 35, finished at $1,068.01 for S06 and $1,060.48 for P12. Path 419 finished at $849.28 and $864.22. This comparison includes later shocks and subsequent sizing changes. On eight of the 64 shock paths each strategy suffered a single loss above 3% of its sizing basis.

## Two further checks

**Volatility.** After inspecting the main results, we varied one factor at a time on the same 64 samples. Amplifying price moves by 35% raised P12's 42-session median to $1,058.83 with 42 profitable finishes and 25.04% worst drawdown. Reducing movement by 30% lowered it to $974.83 with 28 profitable finishes. Keeping the original movement and adding negative drift produced both the best and worst P12 finishes across all experiments, $1,686.33 and $711.76. The worst drawdown was 29.40%. The highest realized balance at any exit was $1,703.35. [Follow-up results](sensitivity-summary.csv) · [Individual accounts](sensitivity.csv)

**Execution.** A separate experiment resampled 15 December quote sessions into 24 paths. E3 halves the allowed price change when refreshing an order. P12/E3 finished profitable on all 24 two-month paths with a 150 ms price check, then only 4/24 at either 50 or 300 ms. Transmission stayed at 250 ms. The original 15-session replay lost $18.91. Repeated days and timing sensitivity make this result fragile. [Quote methods and controls](quotes/QUOTES.md)

## How to interpret and reproduce the study

- We chained five-session blocks from the broker's February 2–December 22, 2026 XAUUSD-STDc M1 archive using relative changes including opening gaps. The initial price and higher-timeframe history come from December 22. Synthetic weekdays preserve the sampled intraday clock. Calendar and holidays are illustrative.
- Each of 64 base samples produced eight related paths. Upward drift adds 0.006 daily log return to 70% of the sampled moves. Downward drift reflects that path in log space. Reversal changes the sign of the added drift halfway through. Quiet and whipsaw variants remove a trailing mean of log returns over 240 and 35 minutes at 48% and 135% movement. Shocks add one random 0.7–2% log jump per five-session block and reverse 65% of it 5–29 minutes later. Random direction reflects individual minutes independently.
- Signals, higher timeframes, stops and sizing are rebuilt from prices. Simulated candle fills cannot recover the actual order of every intraminute move. The two cost cases, paired strategies and shared samples are dependent. The analysis counts target hits at a flat minute close and checks the highest realized balance after any exit. The quote study uses the latter and ending balances.
- Historical replay matched the earlier S06 and P12 trade counts, net and drawdown. A motionless market left both accounts at $1,000. The first sample in each scenario was also regenerated with the second horizon removed from signal calculation. [Control results](checks.csv) · [Source draws and hashes](draws.csv)
- These are hypothetical outcomes from previously studied data. No new demo observations or live orders were used. The [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) covers forward tests and execution delays. The [CFTC discussion of simulated results](https://www.law.cornell.edu/cfr/text/17/4.41) explains hindsight and liquidity limitations.
- In the existing project environment with private archives, run the Python files under `scripts/research/` in order. Use `m1_scenarios.py`, `m1_scenarios_summary.py`, `m1_scenarios_sensitivity.py`, `m1_scenarios_quotes.py`, `m1_scenarios_quotes_timing.py` and `m1_scenarios_view.py`. The fixed strategy files and MT5 program remain unchanged.
