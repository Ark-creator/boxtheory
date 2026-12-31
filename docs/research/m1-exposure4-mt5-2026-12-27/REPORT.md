# Gold M1 | What changed at 4% exposure?

[Interactive comparison](index.html) · [Risk rules](PLAN.md) · [Recorded quotes](quotes/QUOTES.md) · [Price gaps](gaps/GAPS.md) · [Position size limits](limited/LIMITS.md)

**U04 at 4% earned the most over 231 sessions. U04 at 3.5% had a higher median two-month profit and less drawdown.** Neither reached $4,000 from $1,000 within one or two months. Both lost money in the median simulated market and under the median variable execution delay. Keep both in research. No live trading settings changed.

## Same signals, different position sizes

These are offline replays of archived MT5 XAUUSD-STDc data with $1,000 per account, 1:500 modeled leverage and costs included. B02 adds confirmed EMA25 pullbacks to the retest strategy. U04 halves risk on those pullbacks when ATR14 is below eight spreads. The base account runs from February 2 through December 22, 2026. Each two-month window restarts at $1,000.

| Maximum risk per trade | U04 net | U04 max equity drawdown | U04 median two-month net | B02 net | B02 max equity drawdown | B02 median two-month net |
|---|---:|---:|---:|---:|---:|---:|
| 2% original | +$1,567.58 | 8.80% | +$209.28 | +$1,553.81 | 8.80% | +$205.29 |
| 2.5% | +$2,102.59 | 10.88% | +$243.36 | +$2,083.46 | 10.88% | +$243.36 |
| 3% | +$2,707.66 | 12.27% | +$291.63 | +$2,706.84 | 12.27% | +$291.38 |
| 3.5% | +$3,564.24 | 13.41% | +$341.67 | +$3,561.80 | 13.44% | +$341.67 |
| 4% | +$3,845.19 | 14.76% | +$330.42 | +$3,794.13 | 15.66% | +$328.45 |

The original 2% profile limits combined risk and projected daily losses to 3% each. The four higher profiles raise both limits to 4% and scale all sizing tiers. At 4%, strong signals can risk up to $40 on the initial $1,000. Ordinary signals start at $20 and consecutive losses reduce sizing. All open trades share the 4% budget. U04 averaged 1.68% planned risk over 224 trades, with only 16 within 0.05 percentage points of 4%. Gaps and delays can push actual losses higher.

**Raising only the combined limit to 4% had no effect** on either 2026 replay. Raising both combined and daily limits to 4% while keeping trade risk at 2% reduced U04 net to $1,367.05 with 11.45% drawdown. Raising only the strongest tier to 4% alongside those new limits produced $1,986.44 net with 13.28% drawdown. Increasing all tiers changed which trades fit the daily budget and when trading paused. The 4% version took 39 fewer trades than the original U04.

## The one-to-two-month target

U04 at 4% first reached $2,000 on July 8 and $4,000 on October 30, session 194. U04 at 3.5% reached $4,000 on November 9, session 200. Milestones require a minute close with no open trades. The best ending balance in any short test was **$1,823.45**. Each profile used 210 one-month and 189 two-month 2026 starts. Consecutive windows share most of their trades, leaving only five complete back-to-back two-month periods.

| U04 comparison | 3.5% | 4% |
|---|---:|---:|
| Profitable one-month starts in 2026 | 210 / 210 | 199 / 210 |
| Profitable two-month starts in 2026 | 189 / 189 | 189 / 189 |
| Lowest two-month net in 2026 | +$82.92 | +$19.10 |
| Highest two-month net in 2026 | +$657.59 | +$823.45 |
| Profitable higher-cost two-month starts | 186 / 189 | 179 / 189 |
| Profitable older 42-session starts in 2025 | 34 / 39 | 15 / 39 |
| Median older 42-session net | +$57.27 | −$27.21 |
| Profitable simulated 42-session paths | 171 / 512 | 173 / 512 |
| Median simulated 42-session net | −$64.62 | −$72.70 |
| Worst simulated 42-session equity drawdown | 43.36% | 47.51% |

For matching 2026 two-month start dates, 4% beat 3.5% in 95 windows and trailed it in 94. The difference between their separate medians gives little reason to prefer one on its own. The older replay gives a stronger reason to test 3.5% first. It beat 4% on all 39 starts. On the continuous 80-session 2025 account, 3.5% earned $166.77 with 12.33% drawdown and 4% earned $68.01 with 21.54% drawdown.

## What could erase the gains?

- **Execution timing.** On 15 recorded December sessions, both models at 4% earned $68.25 in the main replay and lost money at all five other fixed settings. Omitting December 14 entries turned the main result into a $37.08 loss. Of 64 variable-delay runs, 25 were profitable and 40 had a trade lose more than 4% of its sizing basis. Median net was −$16.81 at 4% and −$23.07 at 3.5%. See the [quote tests](quotes/QUOTES.md).
- **A jump past the stop.** At the most exposed minute for U04 at 4%, a hypothetical 1% adverse gold move cost 62.06% of equity. A 2% jump could have exhausted the account at either 3.5% or 4%. [Gap results](gaps/GAPS.md) show hypothetical uncapped losses before broker intervention, with no estimate of event probabilities.
- **Limiting position value.** An exploratory 20× cap on gross position value at submission reduced the 4% U04 worst modeled 2% gap loss to 40.92% and the continuous net to $2,835.98. A 10× cap reduced those to 20.31% and $1,484.39. We chose these caps after seeing the gap results. [Neither cap produced consistent gains across execution timings](limited/LIMITS.md).

## Scope and verification

The base candle model uses one ounce per lot, a $0.22 spread, $0.10 adverse slippage per fill and $0.07 round-trip fees per ounce. The higher-cost candle replay uses a $0.32 spread and doubles slippage and fees. Recorded quotes supply their own spreads. Drawdown measures the largest percentage decline from a prior equity peak, including open positions. See MetaTrader's [drawdown definitions](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report) and [execution delay guidance](https://www.metatrader5.com/en/terminal/help/algotrading/testing). These results come from the project's offline simulator.

The 512 simulated markets reuse 64 draws of five-session blocks under eight transformations. The 21-session tests use the beginning of the same paths. All models share these draws and historical data previously used in research. Counts measure performance on these tests only. There is no fresh demo validation. The next useful check is to freeze the rules and compare 2%, 3.5% and 4% on unseen demo quotes with measured execution delays before considering real funds.

[Continuous accounts](history.csv) · [Trades](trades.csv) · [Daily balances](daily.csv) · [Milestones](milestones.csv) · [Window results](windows.csv) · [Non-overlapping starts](disjoint.csv) · [Summary](summary.csv) · [Simulated markets](markets.csv) · [By scenario](regimes.csv) · [Draws](draws.csv)

To reproduce in the original workspace with its local MT5 archives, use the project Python environment. Run the following from the repository root.

```powershell
python -B scripts/research/m1_exposure4_study.py history --workers 4
python -B scripts/research/m1_exposure4_study.py windows --workers 7
python -B scripts/research/m1_exposure4_study.py markets --workers 10
python -B scripts/research/m1_exposure4_results.py
python -B scripts/research/m1_exposure4_quotes.py
python -B scripts/research/m1_exposure4_gaps.py
python -B scripts/research/m1_exposure4_limited.py
python -B scripts/research/m1_exposure4_view.py
python -B -m unittest discover -s scripts/research -p "test_m1*.py"
```
