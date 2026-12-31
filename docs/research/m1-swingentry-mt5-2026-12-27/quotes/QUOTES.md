# W02 swing entries on recorded MT5 gold quotes

**W02 opened no positions under the main December timing.** At every risk ceiling, it also sat out 34 of the 64 variable schedules. Each of the remaining 30 schedules produced one losing trade. The recorded quote results fail the study’s requirement for positive main net profit.

H01 allows trend and swing trades. H01D2 disables the trend branch. W02 adds filters to H01D2 for failed breakouts, moves beyond one ATR over three completed minutes and costs above 16% of stop distance. Swing trades retain their original stops and targets. Every replay starts with $1,000 and modeled 1:500 leverage. All three models limit gross position value to six times the smaller of balance and equity at order time. P20, P35 and P40 set ticket risk ceilings of 2%, 3.5% and 4%. Net results are in USD after spread, fees and slippage.

## Recorded sessions

The source is 15 MT5 XAUUSD-STDc quote sessions from December 4–24, 2026. The latest exported quote was December 24 at 20:44:59.931 broker time. No newer verified local archive was available. The terminal SDK and network connections were blocked during replay. None of the models earned a profit under any of the six fixed or 64 variable timing schedules.

| Model | Main trades | Main net | Main drawdown | Fixed inactive / 6 | Variable inactive / 64 | Variable median net | Variable worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| H01-P20 | 13 | -26.55 | 5.22% | 0 | 0 | -37.62 | 5.80% |
| H01-P35 | 13 | -37.48 | 6.28% | 0 | 0 | -43.84 | 7.66% |
| H01-P40 | 13 | -41.23 | 6.65% | 0 | 0 | -47.43 | 8.05% |
| H01D2-P20 | 2 | -16.16 | 2.67% | 1 | 0 | -16.26 | 2.82% |
| H01D2-P35 | 2 | -16.45 | 2.70% | 1 | 0 | -16.52 | 3.19% |
| H01D2-P40 | 2 | -16.45 | 2.70% | 1 | 0 | -16.52 | 3.19% |
| W02-P20 | 0 | 0.00 | 0.00% | 4 | 34 | 0.00 | 1.57% |
| W02-P35 | 0 | 0.00 | 0.00% | 4 | 34 | 0.00 | 1.57% |
| W02-P40 | 0 | 0.00 | 0.00% | 4 | 34 | 0.00 | 1.57% |

The main H01D2 trades on December 16 and 24 followed three-minute moves of 1.65 and 1.36 ATR in the trade direction. W02's one-ATR limit blocked both. The main setting uses a 150 ms price check and 250 ms transit. W02 produced no trades at the main setting, the 300 ms check, the additional 150 ms check on refreshed orders or the doubled fee and slippage setting. It lost $6.52 with the 50 ms check and $6.86 with instant execution. Variable checks range from 50 to 300 ms and transit from 100 to 500 ms, drawn independently per minute. W02’s active runs lost between $6.47 and $6.67 at each risk ceiling. Repeated schedules on one market history do not represent independent trades.

## Resampled sessions

Each row covers the same 48 paths of 42 sessions. The first half ends after session 21. Account state carries over to the second half. “Both halves positive” requires a gain in each half. “Inactive” means no trade across all 42 sessions.

| Timing | Model | Positive | Both halves positive | Inactive | Median trades | Median net | Worst net | Median drawdown | Worst drawdown |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Main | H01-P20 | 3 | 0 | 0 | 40.0 | -66.09 | -139.52 | 8.76% | 15.09% |
| Main | H01-P35 | 7 | 2 | 0 | 39.5 | -59.76 | -173.44 | 9.54% | 19.13% |
| Main | H01-P40 | 7 | 2 | 0 | 39.5 | -62.53 | -185.92 | 9.62% | 20.42% |
| Main | H01D2-P20 | 13 | 6 | 0 | 16.0 | -14.37 | -50.38 | 5.28% | 8.45% |
| Main | H01D2-P35 | 16 | 8 | 0 | 16.0 | -13.04 | -62.54 | 5.84% | 10.47% |
| Main | H01D2-P40 | 18 | 8 | 0 | 16.0 | -12.50 | -62.04 | 5.87% | 10.48% |
| Main | W02-P20 | 41 | 31 | 1 | 9.0 | 21.87 | -10.01 | 3.65% | 5.60% |
| Main | W02-P35 | 46 | 37 | 1 | 9.0 | 31.78 | -4.86 | 3.71% | 5.67% |
| Main | W02-P40 | 46 | 37 | 1 | 9.0 | 33.29 | -3.17 | 3.70% | 5.52% |
| Variable | H01-P20 | 1 | 1 | 0 | 43.0 | -73.36 | -182.29 | 9.54% | 18.23% |
| Variable | H01-P35 | 3 | 1 | 0 | 42.0 | -63.13 | -220.96 | 9.88% | 22.15% |
| Variable | H01-P40 | 6 | 1 | 0 | 40.0 | -60.22 | -230.07 | 9.57% | 23.40% |
| Variable | H01D2-P20 | 11 | 6 | 0 | 17.0 | -22.05 | -56.07 | 5.27% | 9.09% |
| Variable | H01D2-P35 | 15 | 6 | 0 | 17.0 | -15.95 | -73.58 | 5.95% | 11.33% |
| Variable | H01D2-P40 | 16 | 5 | 0 | 16.5 | -14.77 | -76.32 | 5.97% | 11.31% |
| Variable | W02-P20 | 39 | 23 | 0 | 10.0 | 14.91 | -28.06 | 3.78% | 6.70% |
| Variable | W02-P35 | 39 | 27 | 0 | 10.0 | 21.83 | -19.58 | 3.83% | 8.17% |
| Variable | W02-P40 | 39 | 27 | 0 | 10.0 | 22.79 | -17.92 | 3.89% | 8.26% |

W02-P35 gained on 46 paths at main timing and 39 at variable timing. One main path placed no trades. Across the same paths H01D2-P35 gained on 16 and 15, respectively. W02-P35 earned a gain in each half under both timing assumptions on 27 of 48 paths.

## How much depended on repeating a few days?

The 461 W02-P35 trades across all 48 main paths came from just 11 distinct combinations of source date and minute. December 17 at 18:11 was used 79 times across 42 paths. Its gains accounted for 37.2% of total main net profit and 50.7% under variable timing. Together December 17, 7 and 10 contributed 103.0% and 137.7%, respectively. Other days offset part of those gains.

Removing the realized profits and losses from those three dates without changing any other trades left 16 profitable paths and a $0 median at main timing. Under variable timing it left 10 profitable paths and a −$8.19 median. We also reran each account with entries on these source dates disabled, keeping their price history in the indicators. This allows later sizing and loss streaks to change.

| W02-P35 timing | December dates skipped | Positive / 48 | Both halves positive | Inactive | Median trades | Median net |
|---|---|---:|---:|---:|---:|---:|
| Main | 17 | 38 | 19 | 3 | 6.5 | 12.48 |
| Main | 17 and 7 | 28 | 14 | 3 | 6 | 4.01 |
| Main | 17, 7 and 10 | 16 | 4 | 9 | 2 | 0.00 |
| Variable | 17 | 28 | 13 | 0 | 8 | 6.18 |
| Variable | 17 and 7 | 19 | 8 | 0 | 7 | -5.03 |
| Variable | 17, 7 and 10 | 10 | 3 | 1 | 3 | -8.28 |

The dates were selected after reviewing the results. This sensitivity check measures reliance on repeated historical events and does not propose a trading calendar.

[Trades by source date and minute](attribution-trades.csv) · [Contribution by path](attribution.csv) · [Contribution by date](attribution-summary.csv) · [Replays with skipped dates](exclude-top.csv) · [Skipped date summary](exclude-top-summary.csv)

## Verification and limits

The candidate was selected before replay, following the [study plan](../PLAN.md). We checked 210 H01 historical accounts against archived results, 210 H01D2 accounts against the previous implementation and four H01D2 resamples against the prior quote study. All matched. Rebuilding the first 21 sessions separately on the first path of each block type matched all 36 earlier trade ledgers. We checked filled orders against the recorded decision and arrival quotes and verified stop placement, timing and lot sizes.

The new seed 2026122731 produced 48 distinct sequences, excluding prior study paths. Half use individual quote days, half use blocks of up to three consecutive sessions. All dates are matched by weekday. Each source opening gap is carried over from the preceding simulated close. Intraday moves, spreads and quote intervals are retained. Each price path uses 35 calendar days of prior history, then runs once with main timing and once with a new variable delay schedule shared by all models. Block zero in the summary pools both sampling methods.

Reusing 15 days can amplify particular events and cannot represent unseen conditions. Counts describe the tested scenarios and do not estimate future odds.

[Fixed results](fixed.csv) · [Main trades](trades.csv) · [Timing runs](delay.csv) · [Historical summary](historical-summary.csv) · [Path summary](summary.csv) · [All paths](paths.csv) · [Source dates](schedule.csv) · [Controls](controls.csv)
