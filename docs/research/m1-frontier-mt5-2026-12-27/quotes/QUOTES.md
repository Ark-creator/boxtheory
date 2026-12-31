# December MT5 execution checks for B02 and B18 refinements

**All 198 fixed quote tests lost money.** U04 was selected on earlier history. Its sizing rule never reduced a filled order on this sample, and its results matched B02 throughout the randomized checks. We also examined the six-times exposure caps U01 and T01 after reviewing the initial results.

## Fixed timing assumptions

Each account started at $1,000 with modeled leverage of 1:500. All figures are net USD across 15 recorded MT5 XAUUSD-STDc sessions from December 4 to 24, 2026. The 50, 150 and 300 ms columns vary the initial price check with 250 ms transit. The main setting uses 150 ms. Its recheck version adds 150 ms on repriced orders. Higher costs double fees and slippage at the main setting. Instant sets both delays to zero.

| Model | Main trades | 50 ms | 150 ms | 300 ms | Recheck | Higher costs | Instant |
|---|---:|---:|---:|---:|---:|---:|---:|
| S06 | 17 | -12.10 | -46.82 | -87.16 | -48.87 | -53.49 | -14.34 |
| P12 | 17 | -0.29 | -37.81 | -78.37 | -48.61 | -45.37 | -2.59 |
| W6 | 14 | -68.72 | -36.02 | -35.11 | -32.32 | -41.50 | -70.91 |
| B02 | 17 | -60.44 | -46.82 | -87.16 | -48.87 | -53.49 | -63.08 |
| B18 | 14 | -60.65 | -28.37 | -40.58 | -32.32 | -35.25 | -63.29 |
| U04 | 17 | -60.44 | -46.82 | -87.16 | -48.87 | -53.49 | -63.08 |
| U01 | 17 | -20.12 | -19.47 | -50.71 | -37.89 | -26.91 | -21.82 |
| T01 | 15 | -23.97 | -4.26 | -15.70 | -22.18 | -11.13 | -25.67 |

In a separate test we changed only the tolerance for refreshing an order. Applying the tighter E3 policy to B02 reduced its main loss from $46.82 to $28.15. Giving B18 the wider E0 tolerance increased its loss from $28.37 to $47.04. T01 lost $4.26 with E3 and $23.31 with E0.

## Paired timing tests

Each of 64 schedules assigns an independent integer check delay from 50 to 300 ms and a transit delay from 100 to 500 ms to every quote minute. The draws are uniform with seed 20261229. Models receive the same delays for each minute. Each schedule runs again with a 150 ms recheck on repriced orders. The simulated delays reuse the same 6,416,280 recorded quotes. Neither the price sample nor the assumed delays establish real-world probabilities.

| Model | Profitable | Median net | Worst net | Best net | Profitable with recheck | Recheck median |
|---|---:|---:|---:|---:|---:|---:|
| S06 | 10/64 | -46.90 | -92.14 | +21.41 | 9/64 | -46.08 |
| P12 | 13/64 | -37.57 | -88.10 | +27.80 | 9/64 | -42.85 |
| W6 | 5/64 | -37.67 | -80.84 | +23.90 | 6/64 | -39.61 |
| B02 | 2/64 | -51.10 | -95.80 | +20.89 | 5/64 | -48.92 |
| B18 | 8/64 | -28.32 | -82.36 | +46.99 | 8/64 | -38.03 |
| U04 | 2/64 | -51.10 | -95.80 | +20.89 | 5/64 | -48.92 |
| U01 | 0/64 | -22.04 | -53.37 | -0.0004 | 10/64 | -28.90 |
| T01 | 20/64 | -7.78 | -43.14 | +14.59 | 13/64 | -20.80 |

On 57 of 64 schedules without a recheck, T01 both earned more and drew down less than B18. Yet only 20 T01 schedules ended in profit. With the extra check the figure fell to 13, and six schedules were profitable both ways. U01 improved both measures over B02 on 57 schedules and lost money on every schedule without a recheck.

We also blocked entries one broker day at a time while preserving indicator history and recalculating all later orders. B02 and U04 lost money in every case. B18 made money in one of the 15 tests and T01 in four.

[Exploratory comparison](additional-summary.csv) · [Additional timing tests](additional-delay.csv) · [Additional order refresh tests](additional-refresh.csv) · [Additional day omissions](additional-omissions.csv)

[Fixed settings](controls.csv) · [Main trades](trades.csv) · [Main requests](requests.csv) · [Order refresh policy](refresh.csv) · [Paired schedules](delay.csv) · [Day omissions](omissions.csv) · [Summary](summary.csv)

The driver checked order timing, matched fills to trades and reconciled all 745 archived baseline results across fixed settings, randomized schedules and omissions. Reproduce after selection with `scripts/research/m1_frontier_quotes.py` in the existing offline environment.
