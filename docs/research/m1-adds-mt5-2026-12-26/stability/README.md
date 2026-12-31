# Stability of the four MT5 add rules

The [prior base ledger](../../m1-lab-mt5-2026-12-26/trades.csv) covers 2026-02-02 through 2026-12-22 on the broker clock. Each rule traded on 142 of 231 sessions. The 89 inactive days per rule contribute zero. Positions close the same day. The first trade's sizing basis matches that day's starting closed balance. Compounding daily net divided by that balance from $1,000 reconstructs every daily close and the [archived totals](../../m1-lab-mt5-2026-12-26/candles.csv).

L19 allows one position. L20, E06 and L21 require existing positions to have gained at least 1, 0.5 and 0.25 times their initial risk, respectively, before adding. Differences always subtract the comparison rule from L21.

* [Months](monthly.csv) shows the original dollar gains and monthly returns. Paired returns are percentage-point differences. December ends on the 22nd.
* [Concentration](concentration.csv) counts months by return sign. Each row ranks dates and months by its own original dollar gain or paired dollar advantage. The removal columns set those dates' returns to zero on both sides before recompounding. This keeps subsequent percentage returns fixed, unlike the [earlier full rerun](../../m1-lab-mt5-2026-12-26/concentration.csv) that recalculated lot sizes and trades.
* [Bootstrap](bootstrap.csv) uses 50,000 paired paths and NumPy seed 20261226. Each path draws 47 overlapping five-session blocks with replacement from 227 possible starting positions, preserving order within each block and retaining only the first 231 sessions. Every rule and scenario uses identical dates. Neutralization sets 2026-03-18 and 2026-03-19, the two largest L21 gains over E06, to zero for all rules before sampling.

Percentiles are dollar gains over $1,000 or differences in terminal dollars. The below-zero share counts paths ending below $1,000 for one rule or behind the comparator for a pair. These are conditional simulations of previously selected candle results. The resampling preserves short runs and can repeat rare gains, but breaks longer regimes and gives edge dates less weight. It does not replay execution, margin or lot rounding. The shares do not estimate future probabilities.

The final date matters. L21 trailed E06 by $20.71 on 2026-12-22. Only one five-session block includes that date, versus five for an interior date. This can make the resampled L21 advantage look larger than the historical advantage.
