# Earlier daily pauses and smaller positions

**F2 improved the 2026 result against J12, but it still earned $297.48 less than T01A with higher drawdown.** It relied on December 23 to earn a profit in the short quote replay. These were follow-up tests after seeing the initial results. [Plan](PLAN.md) · [Main study](../REPORT.md)

Each account started with $1,000. The J12 and F2 rules halve planned size when spread plus $0.27 exceeds one fifth of ATR14, after applying the 6× exposure cap. F1 and F2 stop taking new entries for the day after a realized gain of 0.25% with no position open. The original threshold is 0.50%. All four models retain the original price stops and targets.

| Model | Size on expensive entries | Daily pause | 2026 net | Max equity drawdown | Trades | July restart | Older net |
|---|---|---:|---:|---:|---:|---:|---:|
| T01A | Usual | 0.50% | +$964.01 | 6.06% | 253 | +$428.88 | +$36.38 |
| J12 | Half | 0.50% | +$572.88 | 6.52% | 293 | +$154.84 | +$24.13 |
| F1 | Usual | 0.25% | +$803.51 | 6.59% | 242 | +$408.05 | +$46.61 |
| F2 | Half | 0.25% | +$666.53 | 6.43% | 254 | +$238.20 | +$0.30 |

A smaller position can take longer to reach the same dollar profit. On J12 the earlier pause removed 39 trades and increased net by $93.65. With T01A's original sizing it removed 11 trades and reduced net by $160.50. This interaction changed direction across periods. [Candle results](history.csv) · [Trade ledger](trades.csv)

F2 had 77 buys and 177 sells and held up to five positions. Under combined cost stress it earned $441.46 with 8.53% drawdown. It improved both measures against J12 on 111 of 189 two-month 2026 starts, yet improved both on **zero** of those starts against T01A. Its 2026 two-month median net was +$71.03, versus +$121.55 on T01A. Only 3 of 39 older 42-session starts were profitable for F2. [Window results](windows.csv) · [Matched comparisons](summary.csv)

## The timing result hinges on one day

Each of the 64 runs uses the same 15 quote sessions and a different simulated execution schedule. The removal test keeps price history intact while blocking new entries on December 23. All other decisions, including size and daily pauses, are recalculated. Each table row uses the same delay schedules.

| Model | Main timing net | Profitable schedules | Median net | Profitable without Dec 23 entries | Median without those entries |
|---|---:|---:|---:|---:|---:|
| T01A | −$3.99 | 25/64 | −$5.79 | 0/64 | −$26.45 |
| J12 | +$9.35 | 51/64 | +$6.43 | 0/64 | −$14.96 |
| F1 | +$8.74 | 37/64 | +$1.76 | 0/64 | −$20.23 |
| F2 | +$9.42 | 58/64 | +$8.21 | 0/64 | −$13.18 |

F2 lost $2.74 with the 300 ms price check. Adding an extra 150 ms check to refreshed orders cut profitable timing schedules to 26/64 and the median to −$5.49. At the main speed, leaving any single day out except December 23 still produced a profit. Leaving out December 23 produced −$13.04. [Fixed settings](quotes.csv) · [Schedule results and day omissions](timing.csv) · [Removed-day tests](removed.csv) · [Summary](removed-summary.csv)

## Simulated prices

The additional 256 simulated markets were defined before running F2. It finished profitable in 131 of 256 standard-cost cases, with median net +$0.72. Replaying F2 on the first 256 simulated prices gave 123 profitable finishes and median −$1.37. The earlier prices were already known. Both sets used the same archive to generate blocks.

| Model | Profitable out of 512 | Median net | Mean net | Worst drawdown | Higher-cost wins | Higher-cost median |
|---|---:|---:|---:|---:|---:|---:|
| T01A | 234 | −$8.53 | +$5.60 | 20.55% | 230 | −$8.22 |
| J12 | 251 | −$1.33 | +$11.07 | 15.62% | 254 | −$0.11 |
| F1 | 230 | −$9.41 | +$6.17 | 16.81% | 233 | −$8.17 |
| F2 | 254 | −$0.62 | +$12.28 | 15.92% | 250 | −$1.59 |

F2 profited on 48/64 whipsaw cases but just 17/64 upward drift cases. Positive averages depend on the stronger winners. The transformations are paired, with arbitrary scenario weights. The averages cannot estimate live returns. An independent 2% adverse gap shock applied to F2's open positions on the 2026 M1 archive produced a worst instantaneous equity loss of 12.06% at unchanged spread. A gap can cross the stop. [Price results by environment](repeat.csv) · [Gap checks](gaps.csv) · [Resampled broker quotes](../blocks/BLOCKS.md)
