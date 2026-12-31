# Gold M1 · Higher exposure on the MT5 feed

**Increasing planned risk to 2% produced a few two-month doubles and drawdowns above 34% for both strategies.** The wins came from overlapping periods. Every risk level lost money on the 15-session replay with a 150 ms quote check and 250 ms transmission. Keep the 0.50% version as the comparison for future research. These results do not support increasing live exposure.

[Interactive comparison](index.html) · [All five risk levels](summary.csv) · [One- and two-month results](window-summary.csv)

## The full history

The study starts with $1,000 on February 2, 2026 and runs through December 22 across 231 broker sessions. Each cell shows the ending balance after modeled costs and the maximum equity drawdown from a peak, including unrealized losses. Stress runs double slippage and fees.

| Planned risk per trade | L21 | WF1 | L21 stressed | WF1 stressed |
|---|---:|---:|---:|---:|
| 0.50% | $1,323.84 / 9.70% | $1,261.01 / 9.93% | $1,177.23 / 15.62% | $1,129.04 / 11.08% |
| 0.75% | $1,504.55 / 14.34% | $1,404.38 / 14.56% | $1,262.28 / 22.90% | $1,188.38 / 16.44% |
| 1.00% | $1,695.08 / 18.94% | $1,552.16 / 19.00% | $1,341.52 / 29.86% | $1,248.75 / 21.49% |
| 1.50% | $2,100.51 / 28.54% | $1,866.08 / 27.30% | $1,488.02 / 42.34% | $1,352.11 / 31.26% |
| 2.00% | $2,520.54 / 37.82% | $2,192.49 / 34.81% | $1,597.46 / 53.20% | $1,433.26 / 40.56% |

Bigger positions left the trade sequence unchanged in each candle scenario. At 2%, L21's worst equity decline took it from $2,175.36 to $1,352.72. Up to five simultaneous positions brought combined planned risk to 9.97% and peak modeled margin use to 11.39% of equity. WF1 held up to four positions with 7.99% combined risk. A single stop cost about 2.29% at worst for each strategy. The 2% budget amounts to $20 initially and changes with the account.

Results depend heavily on dates. Skipping March 18–19 entries reduced L21's 2% profit from $1,520.54 to $380.50. On 80 earlier eligible sessions from August–December 2025 it lost $265.87 with a 42.59% drawdown. WF1 used that earlier sample to choose its rules, so it has no comparable earlier evaluation.

## Did $1,000 double within two months?

Each start used a fresh account and a full replay with resizing. None of the 210 one-month starts per configuration reached $2,000 in closed balance. Only the 2% tests reached it in two months.

| Two-month outcome at 2% | L21 | WF1 |
|---|---:|---:|
| Starts evaluated | 189 | 189 |
| Reached $2,000 with no open trades | 2 | 11 |
| Ended at $2,000 or more | 0 | 7 |
| Ended below $1,000 | 72 | 51 |
| Ended below $800 | 10 | 16 |
| Worst ending balance | $724.93 | $716.44 |
| Median ending balance | $1,032.23 | $1,065.87 |
| Best ending balance | $1,965.47 | $2,017.45 |

The L21 run starting February 2 reached $2,006.32 with all positions closed on March 20, then finished the two months at $1,838.18. The strategy continued trading after it hit the target.

The seven successful WF1 starts fell between October 5 and 14. They shared a buy opened December 4 at 17:49 broker time and closed an hour later. The seven starts produced only two distinct final balances. Overlap makes the count unsuitable as an estimate of future success.

We reran the [13 periods that reached the target](target-check.csv). None finished above $2,000 with a $0.32 spread or with doubled fees and slippage. For the 12 that overlapped recorded ticks, we kept the earlier candle simulation and carried the balance into a [quote replay from December 4](target-quotes.csv). Immediate execution preserved the seven successes. The simulated 150 ms check rejected the December 4 buy because the quote changed. No period in that check finished at $2,000.

## Separate execution test

Each account restarts at $1,000 on December 4 and runs through December 24, using 6,416,280 recorded ticks across 15 sessions. At 2%, immediate entries lost $88.68 for L21 and $2.51 for WF1. A 150 ms bid and ask check followed by 250 ms in transit produced losses of $115.29 and $77.58. The timing assumptions are simulations. These dates overlap the longer test and the profits cannot be added.

## Method and limitations

- Offline Python simulation of archived MT5 XAUUSD-STDc data. The histories have already been used for tuning. No terminal settings, expert code, live positions or orders changed.
- The only deliberate strategy change was planned stop risk per entry. L21 retained its long and short signals, adaptive brackets, profit threshold for same-direction additions, ten simultaneous tickets and ten entries per day as upper limits. WF1 reused its original monthly choices from the prior 60 sessions, keeping selection separate from sizing. The existing expert remains unchanged.
- Sizing uses the lower of balance and equity, one ounce per modeled lot, a 0.01-lot step and 1:500 modeled leverage. Fixed candle spread is $0.22 per ounce, adverse movement $0.10 per fill and fee $0.07 per ounce for a round trip. Recorded ticks supply observed spreads. Entry delays leave order size, stop and target fixed once submitted. Stops can lose more than budgeted. Candle drawdown includes conservative intraminute extremes. No extra exit delay is simulated.
- This is a local replay. [MetaTrader's test settings](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explain the separate roles of leverage and simulated execution delay. The 0.50% replays matched the prior study, including every one- and two-month ending balance. All 3,990 windows overlap within each series. End dates are exclusive.

[Full candle tests](candles.csv) · [Base trades](trades.csv) · [L21 windows](windows-L21.csv) · [WF1 windows](windows-WF1.csv) · [Quote tests](ticks.csv) · [Quote trades](tick-trades.csv) · [Simulated requests](requests.csv)

To reproduce in the project with the private archives and previous WF1 schedule, run `mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_exposure.py`.
