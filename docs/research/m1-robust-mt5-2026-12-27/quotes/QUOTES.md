# W6 and alternatives on the original MT5 quote sequence

**B16 beat W6 under all 64 randomized timing schedules without a recheck. It still lost money under 47 of those schedules.** Just four B16 schedules were profitable both with and without the recheck. All 198 fixed tests lost money, covering 33 strategies at six settings.

## Fixed delays

The original December 4–24, 2026 replay covers 6,416,280 MT5 XAUUSD-STDc quotes and 15 broker sessions. Each simulation starts with $1,000 at modeled 1:500 leverage. Results are net USD. The first three checks use 250 ms transit. The recheck adds 150 ms to refreshed orders only. The cost test doubles slippage and fees. Both use a 150 ms initial check. Instant delivery sets both delays to zero.

| Model | Main trades | 50 ms | 150 ms | 300 ms | Recheck | Higher costs | Instant |
|---|---:|---:|---:|---:|---:|---:|---:|
| S06 | 17 | -12.10 | -46.82 | -87.16 | -48.87 | -53.49 | -14.34 |
| P12 | 17 | -0.29 | -37.81 | -78.37 | -48.61 | -45.37 | -2.59 |
| W6 | 14 | -68.72 | -36.02 | -35.11 | -32.32 | -41.50 | -70.91 |
| B16 | 14 | -12.38 | -28.37 | -40.58 | -32.32 | -35.25 | -14.49 |

The trade count uses the 150 ms check. B16 is the earlier V5, with identical outcomes at all six settings. At the main timing, switching only the quote refresh from E0 to the tighter E3 reduced S06’s loss to $28.15 and P12’s to $18.91. Giving W6 the wider E0 allowance increased its loss to $59.44. None of the 18 alternative refresh tests made money.

## Shared timing schedules

Each of 64 schedules assigns every broker minute an independent initial check from 50 to 300 ms and transit from 100 to 500 ms. Both delays use uniform integer draws with seed 20261229. Models receive identical timings for the same signal minute. Every schedule runs twice, once with a further 150 ms check on repriced orders. These are assumed delays. The 64 schedules repeat the same prices and cannot estimate future profitability.

| Model | Profitable | Median net | Lowest net | Highest net | Profitable with recheck | Recheck median |
|---|---:|---:|---:|---:|---:|---:|
| S06 | 10/64 | -46.90 | -92.14 | +21.41 | 9/64 | -46.08 |
| P12 | 13/64 | -37.57 | -88.10 | +27.80 | 9/64 | -42.85 |
| W6 | 5/64 | -37.67 | -80.84 | +23.90 | 6/64 | -39.61 |
| B16 | 17/64 | -23.15 | -77.86 | +53.20 | 12/64 | -32.37 |

The median difference between B16 and W6 on matched schedules was +$18.11. With the extra recheck B16 finished ahead in 41 of 64 cases and the median advantage fell to $4.47.

We also blocked entries for one session at a time while retaining all price history and recalculating subsequent order sizes. Only skipping December 21 made B16 profitable, at +$17.04. Skipping December 23 worsened its net to −$63.09. S06, P12 and W6 lost in every omission test.

[All fixed checks](controls.csv) · [Main trades](trades.csv) · [Main requests](requests.csv) · [Quote refresh alternatives](refresh.csv) · [Paired delays](delay.csv) · [Day omissions](omissions.csv) · [Summary](summary.csv)

The study verified 18 archived S06, P12 and W6 controls and checked all submitted and filled requests. To reproduce the results after selection, run `scripts/research/m1_robust_quotes.py` in the project Python environment with the original private archive. No account connection or live orders.
