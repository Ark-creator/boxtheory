# MT5 quote replay and weekday resampling

**All 60 tests on the original quote sequence lost money.** V7 had the smallest main loss at $6.40. Its nine original entries lost $3.95, its eight range sweeps lost $2.45 and no added trend pullbacks filled. Six trades took partial profits. With a faster price check the total loss widened to $57.30.

## December 4–24, 2026

Each account starts with $1,000 at modeled 1:500 leverage. The table reports net profit or loss in USD after costs for all 15 recorded sessions. The main timing assumes a 150 ms price check and 250 ms transit. Other columns change only the indicated condition. The recheck adds 150 ms for a refreshed request. Higher costs double fees and slippage.

| Model | Trades | Main net | Main drawdown | 50 ms check | 300 ms check | Recheck | Higher costs | Instant |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| S06 | 17 | -46.82 | 8.47% | -12.10 | -87.16 | -48.87 | -53.49 | -14.34 |
| P12 | 17 | -37.81 | 8.22% | -0.29 | -78.37 | -48.61 | -45.37 | -2.59 |
| V1 | 17 | -46.82 | 8.47% | -12.10 | -87.16 | -48.87 | -53.49 | -14.34 |
| V2 | 23 | -38.69 | 6.74% | -63.39 | -51.72 | -40.97 | -46.80 | -65.19 |
| V3 | 17 | -49.92 | 7.95% | -6.95 | -81.89 | -47.73 | -55.65 | -9.26 |
| V4 | 17 | -58.41 | 8.48% | -28.88 | -88.98 | -48.87 | -64.05 | -31.07 |
| V5 | 14 | -28.37 | 5.49% | -12.38 | -40.58 | -32.32 | -35.25 | -14.49 |
| V6 | 17 | -7.64 | 4.30% | -55.31 | -24.40 | -23.24 | -35.40 | -56.86 |
| V7 | 17 | -6.40 | 4.31% | -57.30 | -21.61 | -25.09 | -26.27 | -58.94 |
| P12E3 | 14 | -18.91 | 4.67% | -0.29 | -47.56 | -36.79 | -26.74 | -2.59 |

## Resampled paths

Each cell shows how many of the 16 paths finished above $1,000 and the median final balance in USD. The 21-session results use the first half of the 42-session paths.

| Model | 21 sessions, main | 42 sessions, main | 42 sessions, 50 ms | 42 sessions, 300 ms | 42 sessions, higher costs |
|---|---:|---:|---:|---:|---:|
| S06 | 2/16, $939.02 | 3/16, $908.28 | 2/16, $864.62 | 3/16, $846.28 | 0/16, $870.67 |
| P12 | 2/16, $940.24 | 3/16, $917.80 | 2/16, $878.79 | 3/16, $864.19 | 0/16, $880.25 |
| V6 | 6/16, $984.97 | 3/16, $956.60 | 1/16, $841.97 | 7/16, $982.23 | 3/16, $938.60 |
| V7 | 5/16, $986.67 | 4/16, $955.34 | 1/16, $840.53 | 7/16, $971.97 | 2/16, $941.23 |
| P12E3 | 9/16, $1,014.56 | 13/16, $1,122.52 | 2/16, $878.79 | 4/16, $926.66 | 10/16, $1,061.43 |

At 42 sessions V7 improved on P12 in 12 paired main runs, yet only four V7 accounts made money. It beat P12E3 in two. Its worst equity drawdown was 20.39%, compared with 19.50% for P12 and 13.02% for P12E3 under the same timing.

Only two P12E3 paths stayed profitable across all three check times. Each of the other strategies managed that in one path. No simulated account reached $4,000. The highest realized balance was $1,288.40 and the highest ending balance was $1,262.05.

## What the test covers

S06 and P12 retain their existing rules. P12E3 uses P12 with the stricter E3 quote refresh. V1 skips extreme conditions. V2 also adapts entries to market conditions. V3 changes sizing with volatility, V4 takes partial profits and V5 checks execution conditions. V6 combines the changes on S06 and V7 combines them on P12.

The simulations recycle the same 6,416,280 MT5 XAUUSD-STDc quotes, with just three source sessions per weekday. Eight paths resample individual days with replacement. Eight use blocks of up to three consecutive sessions. Each sampled day matches the destination weekday. Both bids and asks move by the same amount to preserve the recorded opening gap, intraday price changes, spread and quote timing. Completed history through December 24 initializes the indicators. The model rebuilds signals on each path and verifies that all 21-session trades match the first half of the corresponding 42-session replay.

Seed 20261228 produced 16 distinct schedules, all different from those in the earlier study. Reusing the same observations cannot establish future probabilities or validate a real broker delay. The 21 and 42 trading sessions approximate one and two months. The main trade ledger records partial-exit times in broker calendar seconds.

[December comparisons](controls.csv) · [Main trades](trades.csv) · [Main requests](requests.csv) · [Scenario summary](summary.csv) · [Matched comparisons](paired.csv) · [Individual results](paths.csv) · [Draws](schedule.csv)

Run `scripts/research/m1_climate_quotes.py` in the existing project Python environment with the private archive and previous comparison tables. The study uses no live connection.
