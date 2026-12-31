# How much did the December 23 quote sequence matter?

**J12 finished ahead on 31 of the 32 original draws. Only 20 remained profitable in all three versions.** The strongest primary result depends on how often the same December prices recur. The highest realized balance across the six main models was $1,159.57. None reached $4,000.

## Results across 32 paired 42-session paths

Each cell reports the number finishing above $1,000, the median ending balance in USD and the largest equity drawdown across the 32 paths. Drawdown includes open trades. Every account began flat at $1,000 with modeled 1:500 leverage. All cases use a 150 ms price check, 250 ms transit and the original spread, fee and slippage assumptions.

| Model | Original draws | Replace December 23 with December 9 | Replace December 23 with December 16 |
|---|---:|---:|---:|
| T01A | 28/32 · $1,032.45 · 11.13% | 22/32 · $1,019.61 · 8.44% | 18/32 · $1,005.42 · 10.23% |
| U01B | 6/32 · $951.69 · 16.95% | 3/32 · $929.17 · 14.84% | 3/32 · $903.54 · 17.51% |
| J12 | 31/32 · $1,034.77 · 6.78% | 25/32 · $1,019.72 · 4.57% | 21/32 · $1,011.73 · 5.55% |
| K11 | 5/32 · $949.55 · 15.99% | 4/32 · $944.95 · 14.08% | 2/32 · $913.21 · 17.20% |
| K06 | 6/32 · $951.99 · 16.93% | 3/32 · $929.26 · 14.82% | 3/32 · $903.75 · 17.51% |
| U04 | 9/32 · $951.37 · 23.21% | 6/32 · $919.44 · 20.94% | 3/32 · $881.66 · 22.95% |

J12 finished with less than in the corresponding original draw in 23 matched comparisons using December 9 and 25 using December 16. The median changes from the corresponding original path were −$19.55 and −$21.81. T01A was profitable in all three versions of 16 draws. U01B, K06 and U04 managed that on three draws each, and K11 on two.

## Separate follow-up on F2

F2 pauses new entries at a 0.25% realized daily gain when flat, compared with J12’s 0.50%. F2 remained profitable in all three versions on 17 draws. No F2 run reached $4,000. The median change compares F2 with J12 on matched draws. The last column counts draws with both higher net profit and lower equity drawdown than J12.

| F2 test | Profitable | Median finish | Worst drawdown | Median change | Improved both |
|---|---:|---:|---:|---:|---:|
| Original | 28/32 | $1,029.46 | 6.78% | −$3.64 | 8/32 |
| December 9 substitution | 23/32 | $1,014.61 | 4.55% | −$3.99 | 6/32 |
| December 16 substitution | 20/32 | $1,007.35 | 5.84% | −$3.90 | 8/32 |

[Follow-up summary](follow-summary.csv) · [F2 paired runs](follow-paths.csv) · [F2 December control](follow-controls.csv)

## What the substitution tests

We resampled entire quote days from the 15 recorded XAUUSD-STDc sessions of December 4–24, 2026. Each synthetic day drew one of three matching weekdays with replacement, using seed 20261230. The 32 synthetic calendars run from December 28 to February 24, skipping weekends and January 1. Forty-two trading sessions approximate two months.

For each path we reran all six models twice. The first rerun replaced **every** sampled December 23 with December 9. The other used December 16. All three dates were Wednesdays. Every original draw included December 23 at least once, with 104 occurrences in total and one to six per path. Each paired version keeps the same dates and all other source days. It preserves the selected day's source opening gap relative to the preceding simulated close, translates bid and ask together, and retains quote intervals. Later absolute price levels, entries and position sizes can therefore change.

The same completed 35 calendar days through December 24 initialize indicators, including the observed December 23 in warmup. Only the simulated trading days are substituted. The driver rebuilds all timeframes from the translated minute bars. Signals for the first 21 sessions matched separately truncated histories, and trades preceding the first changed day matched across versions. Tests checked lot increments, planned risk, actual order fills and seven recorded December controls.

We examined December 23 after reviewing the original data. Repeating a single replacement day changes the mix of observed trends, reversals and execution conditions together. The test measures sensitivity to this choice. These reused prices cannot establish future success rates, and the 96 paired versions supply only 32 underlying schedules.

[Summary](summary.csv) · [Individual runs](paths.csv) · [Source days](schedule.csv) · [Historical controls](controls.csv)

Reproduce offline with `scripts/research/m1_stability_blocks.py` using the existing private MT5 archive, then rerun it with `--follow` for F2.
