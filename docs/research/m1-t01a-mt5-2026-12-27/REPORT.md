# T01A and U04 at up to 4% risk

[Interactive comparison](index.html) · [Test plan](PLAN.md) · [Recorded quote results](quotes/QUOTES.md) · [Adverse price jumps](gaps/GAPS.md)

**T01A retained much more equity in the gap tests. Raising its risk ceiling from 2% to 4% added just $5.21 to the median two-month profit while increasing full-period equity drawdown from 6.06% to 11.15%.** The evidence supports keeping T01A as a research benchmark. All 30 fixed quote tests lost money and there is no fresh demo validation.

## Results after modeled costs

Each account started at $1,000 with modeled 1:500 leverage. The continuous replay covers 231 XAUUSD-STDc sessions from February 2 through December 22, 2026. Each of the 189 overlapping two-month windows restarts at $1,000.

| T01A ceiling | Net profit | Ending balance | Max equity drawdown | Median two-month net | 2025 net over 80 sessions | Higher-cost 2026 net |
|---|---:|---:|---:|---:|---:|---:|
| 2% | $964.01 | $1,964.01 | 6.06% | $121.55 | $36.38 | $644.02 |
| 2.5% | $1,051.91 | $2,051.91 | 7.49% | $119.12 | $27.15 | $712.07 |
| 3% | $1,049.55 | $2,049.55 | 8.64% | $122.81 | $22.89 | $800.19 |
| 3.5% | $1,209.01 | $2,209.01 | 9.87% | $126.86 | $15.61 | $863.96 |
| 4% | $1,314.16 | $2,314.16 | 11.15% | $126.75 | $8.84 | $816.28 |

**Why 4% changed less than expected.** T01A checks execution prices, limits gross open position value at submission to six times the smaller of balance and equity, and pauses new entries when flat and up at least 0.5% for the day. We scaled every adaptive sizing tier before applying the cap. The original 2% setting keeps 3% combined and daily risk limits. Higher settings allow 4% combined planned risk and a projected daily loss of 4%. The cap reduced 231 of 250 trades at the 4% setting. Planned risk averaged 0.69% and only two trades came within 0.05 percentage points of 4%. The 77 buys and 173 sells averaged 1.08 trades per session.

**The short-term goal remained out of reach.** At 4%, T01A first doubled on November 5. Its best historical two-month finish was $1,368.40. All 189 two-month windows were profitable in 2026, but they contain only five complete non-overlapping periods. Only 8 of 39 older 42-session starts were profitable. No one- or two-month replay or simulated path reached $4,000 while flat.

## How it compares with U04

| At 4% | T01A, original 6× cap | U04, original | U04, added 6× cap |
|---|---:|---:|---:|
| Full 2026 net | +$1,314.16 | +$3,845.19 | +$1,016.51 |
| Max equity drawdown | 11.15% | 14.76% | 11.15% |
| December quotes, main timing | −$5.62 | +$68.25 | −$14.68 |
| Median net with variable delays | −$7.21 | −$16.81 | −$15.10 |
| Profitable delay tests | 16/64 | 25/64 | 5/64 |

The added U04 cap is an exploratory comparison run after seeing T01A's historical result. Both capped versions follow the same gross position limit. Differences in execution filters, sizing and profit pauses remain. The T01A advantage of $297.66 over capped U04 uses unrounded account results. [Capped account results](u04-capped-history.csv) · [Capped quote trials](u04-capped-quotes.csv) · [Summary](u04-capped-summary.csv)

**Stress scenarios at 4%.** T01A beat original U04 on both profit and drawdown in 365 of 512 matched 42-session simulations. Drawdown was lower in 507. T01A posted a median profit of $1.28 with 261 profitable paths and a worst drawdown of 25.16%. Original U04 posted a median loss of $72.70 with 173 profitable paths and a worst drawdown of 47.51%. Under higher costs, T01A's simulated median was $0.00. At the most exposed minute, a hypothetical 2% adverse jump in gold cost 12.17% of T01A equity and could exhaust original U04. These independent shocks assume no intervening fill or liquidation.

**Interpretation.** Keep the 2% T01A profile as a lower-drawdown benchmark. The additional 2026 gains at 4% came with weaker older results and fewer profitable timing tests. In December, the 4% setting beat the 2% setting on net in only 2 of 64 matched delay schedules. The next meaningful check is a frozen comparison on unseen demo quotes with measured delays. No real account or terminal settings changed.

## Data and checks

This offline study uses archived MT5 data. The base candle model uses a $0.22 spread, $0.10 adverse slippage per fill and a $0.07 round-trip fee per ounce. The stress test uses a $0.32 spread and doubles slippage and fees. The 15 recorded December sessions use actual bid and ask quotes with modeled execution timing. Equity drawdown measures the largest percentage decline from a prior peak including open trades. MetaTrader describes [relative drawdown](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report) and [execution delay testing](https://www.metatrader5.com/en/terminal/help/algotrading/testing).

The 512 paths reuse 64 draws of five-session blocks under eight transformations. The 21-session tests use the beginning of the corresponding 42-session paths. The historical archive and scenarios informed earlier strategy development. The results cannot establish probabilities of future gains. The original T01A controls matched on four continuous histories, 627 rolling windows, 512 simulated 42-session paths, 149 quote replays and three gap sizes.

[History](history.csv) · [Trades](trades.csv) · [Daily balances](daily.csv) · [Milestones](milestones.csv) · [Summary](summary.csv) · [All starts](windows.csv) · [Separate starts](disjoint.csv) · [Paired simulations](paired.csv) · [Market results](markets.csv) · [Regimes](regimes.csv) · [Draws](draws.csv)

To reproduce from the repository with the project Python environment and original local archives, run the following.

```powershell
python -B scripts/research/m1_t01a_study.py history
python -B scripts/research/m1_t01a_study.py windows
python -B scripts/research/m1_t01a_study.py markets
python -B scripts/research/m1_t01a_study.py summary
python -B scripts/research/m1_t01a_quotes.py
python -B scripts/research/m1_t01a_gaps.py
python -B scripts/research/m1_t01a_control.py
python -B scripts/research/m1_t01a_view.py
python -B -m unittest discover -s scripts/research -p "test_m1*.py"
```
