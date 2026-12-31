# T01A on recorded MT5 gold quotes

**T01A lost money in all 30 fixed tests.** Raising the ticket risk ceiling from 2% to 4% reduced the number of profitable timing replays from 25 to 16 out of 64. Both sets had negative median returns.

We replayed 15 XAUUSD-STDc sessions from December 4–24, 2026, starting each account at $1,000 with modeled leverage of 1:500. Each column below gives net USD after modeled costs. All profiles retain T01A's 6× limit on gross position value at order time and its daily pause after realizing a gain of at least 0.5% while flat. P20 limits projected combined and daily risk to 3% each. The other profiles use 4% for each limit.

| Ticket ceiling | Main | Fast | Slow | Double costs | Recheck | Instant | Main equity drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| P20 · 2% | −3.99 | −0.58 | −5.70 | −11.13 | −22.18 | −2.31 | 1.96% |
| P25 · 2.5% | −2.08 | −2.09 | −5.70 | −9.18 | −22.18 | −3.93 | 2.11% |
| P30 · 3% | −3.09 | −3.36 | −5.70 | −9.16 | −22.18 | −5.19 | 2.24% |
| P35 · 3.5% | −4.36 | −4.62 | −5.70 | −10.41 | −22.18 | −6.44 | 2.37% |
| P40 · 4% | −5.62 | −5.89 | −5.70 | −11.72 | −22.18 | −7.69 | 2.49% |

The main, fast and slow checks take 150, 50 and 300 ms respectively, followed by 250 ms of transit. The cost test doubles fees and slippage under main timing. Recheck adds 150 ms on refreshed requests. Instant removes both delays.

All five main replays closed 13 trades, including eight buys and five sells. P40 buys lost $13.06 and sells earned $7.44. The 6× limit reduced 12 of 13 P40 order sizes. The median planned risk was 0.570% per trade and the maximum was 0.997%. Across all 745 replays, the highest planned ticket risk was 1.137%, the highest at fill was 1.205% and the largest realized loss was 1.218% on one trade. Cumulative realized session losses reached 2.578%.

## Sensitivity to timing and individual sessions

Each profile used the same 64 schedules. Check delays ranged from 50 to 300 ms and transit from 100 to 500 ms, drawn independently by minute with seed 20261229. An extra test repeated each schedule with a further 150 ms on refreshed orders. These are hypothetical delays on one recorded market path. Counts describe these replays and do not estimate future odds.

| Profile | Positive / 64 | Median net | Worst net | Worst drawdown | Extra positive / 64 | Extra median net |
|---|---:|---:|---:|---:|---:|---:|
| P20 | 25 | −5.79 | −33.31 | 5.13% | 16 | −13.13 |
| P25 | 21 | −4.57 | −32.43 | 5.38% | 16 | −13.48 |
| P30 | 20 | −5.34 | −34.98 | 5.63% | 15 | −15.11 |
| P35 | 18 | −6.54 | −36.43 | 5.77% | 13 | −15.71 |
| P40 | 16 | −7.21 | −37.70 | 5.90% | 13 | −16.34 |

P40 beat P20 on net in only two of the 64 schedules. Neither of those two had lower drawdown. Against B02-P40 in the [matched timing runs](delay.csv), T01A-P40 produced higher net and lower drawdown together in 35 of 64 schedules. Its worst loss with the extra check was $50.48.

Skipping entries one session at a time while preserving price history and recalculating the account left P40 profitable in three of 15 runs. Skipping December 23 resulted in a $27.81 loss. Skipping December 24 resulted in a $19.77 gain.

All 149 P20 controls matched the prior T01A study. Checks covered the order timing, lots calculated at the decision quote, frozen stops and targets, account balances and exposure limits. No broker connection or live orders were used.

[Fixed results](fixed.csv) · [Summary](summary.csv) · [Timing runs](delay.csv) · [Omissions](omissions.csv) · [Main trades](trades.csv) · [Main orders](requests.csv)
