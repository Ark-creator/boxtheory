# U04 protection study on archived MT5 quotes

**G15 lost money in all 210 historical quote replays.** Each replay had a smaller loss than V04 and lower drawdown than either comparison strategy. No G15 profile passed the recorded quote requirements. All these accounts reuse the same price history.

The last XAUUSD-STDc quote in the verified local export was December 24 at 20:44:59.931 broker time. No new verified capture was available. The tests use 15 recorded sessions from December 4–24, 2026. The replay blocks network connections and imports of the trading SDK.

Each simulated account starts at $1,000 with 1:500 modeled leverage. The maximum ticket risk at submission is 2% for P20, 3.5% for P35 and 4% for P40. P20 has 3% combined and daily loss budgets. The other two profiles have 4% budgets. See the [study plan](../PLAN.md) for the sizing rules. Dollar figures are net of spread, fees and modeled slippage.

## Recorded quote sequence

Main timing allows 150 ms for the price check and 250 ms for transit. The five other settings use a 50 or 300 ms check, an extra 150 ms on refreshed requests, doubled slippage and fees, or no delays. The 64 variable schedules pair independent 50–300 ms checks and 100–500 ms transit times by minute across all nine accounts. Each test uses the same recorded prices.

| Model | Main trades | Main net | Main drawdown | Fixed positive / 6 | Variable positive / 64 | Variable median net | Variable worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 17 | -46.82 | 8.47% | 0 | 2 | -51.10 | 10.80% |
| U04-P35 | 12 | 50.91 | 10.79% | 1 | 25 | -23.07 | 14.17% |
| U04-P40 | 11 | 68.25 | 12.24% | 1 | 25 | -16.81 | 16.02% |
| V04-P20 | 11 | -36.26 | 5.08% | 0 | 0 | -36.18 | 5.12% |
| V04-P35 | 11 | -42.12 | 6.32% | 0 | 0 | -42.44 | 6.82% |
| V04-P40 | 11 | -44.14 | 6.51% | 0 | 0 | -44.27 | 7.25% |
| G15-P20 | 11 | -30.27 | 3.91% | 0 | 0 | -30.38 | 3.95% |
| G15-P35 | 11 | -34.05 | 4.28% | 0 | 0 | -33.98 | 4.33% |
| G15-P40 | 11 | -34.05 | 4.28% | 0 | 0 | -33.98 | 4.33% |

Each G15 main replay opened 11 trades, including 3 buys and 8 sells. Two trades made money. The December 14 short tightened its stop four times and closed at its target. Five orders had additional size reductions. The 4× gross position limit and adaptive budgets held maximum planned ticket risk to 0.752% for P35 and P40. Those two profiles matched on net profit, drawdown and trade counts under all 70 recorded settings.

## Dependence on individual sessions

Each P35 replay skipped entries on one recorded date, kept the quotes in the indicator history and recomputed subsequent positions and account state. We tested each of the 15 omissions with main timing and all 64 variable schedules.

All 975 G15-P35 variations lost money. Skipping December 21 helped most at main timing, reducing the loss from $34.05 to $20.20. Skipping December 14 increased it to $39.65. U04-P35’s $50.91 main profit turned into a loss when entries on December 8, 14 or 23 were skipped separately.

The table ranks the 15 omissions by net result. For variable delays each date is represented by its median over 64 schedules.

| Model | Timing | Worst date to skip | Net | Best date to skip | Net | Positive / 15 |
|---|---|---|---:|---|---:|---:|
| U04-P35 | Main | 2026-12-14 | -40.82 | 2026-12-24 | 93.70 | 12 |
| U04-P35 | Variable median | 2026-12-23 | -82.19 | 2026-12-11 | 50.58 | 4 |
| V04-P35 | Main | 2026-12-14 | -58.50 | 2026-12-21 | -23.12 | 0 |
| V04-P35 | Variable median | 2026-12-14 | -58.52 | 2026-12-21 | -23.31 | 0 |
| G15-P35 | Main | 2026-12-14 | -39.65 | 2026-12-21 | -20.20 | 0 |
| G15-P35 | Variable median | 2026-12-14 | -39.50 | 2026-12-21 | -20.15 | 0 |

## Longer blocks

Each row covers 48 distinct 42-session sequences. We reused each price sequence with main timing and with one new variable schedule shared by all models. Account state carries forward after session 21. “Both halves positive” requires positive net in both halves. The last two columns count paths with higher net and lower equity drawdown than the named model at the same ticket ceiling. A higher net can still mean a loss.

| Timing | Model | Positive | Both halves positive | Median net | Worst net | Median drawdown | Worst drawdown | Beat U04 | Beat V04 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Main | U04-P20 | 17 | 7 | -43.52 | -229.76 | 10.57% | 24.93% | - | 9 |
| Main | U04-P35 | 23 | 16 | -12.42 | -243.17 | 13.71% | 27.62% | - | 1 |
| Main | U04-P40 | 24 | 16 | 0.48 | -273.28 | 15.51% | 30.93% | - | 1 |
| Main | V04-P20 | 7 | 3 | -55.30 | -117.44 | 7.21% | 12.71% | 25 | - |
| Main | V04-P35 | 6 | 1 | -67.01 | -165.22 | 8.98% | 17.44% | 14 | - |
| Main | V04-P40 | 6 | 1 | -68.06 | -176.31 | 9.74% | 18.54% | 14 | - |
| Main | G15-P20 | 4 | 1 | -40.94 | -85.30 | 5.24% | 9.21% | 28 | 30 |
| Main | G15-P35 | 2 | 1 | -47.99 | -98.63 | 5.90% | 10.53% | 15 | 35 |
| Main | G15-P40 | 2 | 1 | -47.99 | -98.63 | 5.90% | 10.53% | 16 | 38 |
| Variable | U04-P20 | 7 | 2 | -74.26 | -225.68 | 12.82% | 24.53% | - | 5 |
| Variable | U04-P35 | 16 | 6 | -51.60 | -224.00 | 16.26% | 26.87% | - | 1 |
| Variable | U04-P40 | 16 | 6 | -57.77 | -246.81 | 18.42% | 29.54% | - | 1 |
| Variable | V04-P20 | 7 | 3 | -61.19 | -133.71 | 8.14% | 14.32% | 33 | - |
| Variable | V04-P35 | 5 | 1 | -70.15 | -176.42 | 9.47% | 18.87% | 20 | - |
| Variable | V04-P40 | 5 | 1 | -74.44 | -186.53 | 10.06% | 19.94% | 21 | - |
| Variable | G15-P20 | 1 | 1 | -45.11 | -87.61 | 5.39% | 9.43% | 33 | 32 |
| Variable | G15-P35 | 1 | 1 | -51.54 | -99.48 | 6.22% | 10.61% | 24 | 34 |
| Variable | G15-P40 | 1 | 1 | -51.54 | -99.48 | 6.22% | 10.61% | 24 | 35 |

**Only path 37 earned a profit in both halves for G15.** This held at all three risk ceilings and both timings. Path 37 repeats the December 9, 10, 11, 14 and 15 block seven times. G15-P35 earned $44.91 on that path at main timing and $35.13 with variable delays. Removing it leaves no profitable G15 paths under variable delays. Every G15 replay using ten-session blocks lost money.

G15-P35 made a median of 31 trades at main timing and 32 with variable delays. Its median equity drawdown at main timing was 5.90%, compared with 8.98% for V04 and 13.71% for U04. Its median loss of $47.99 was smaller than V04’s $67.01 and larger than U04’s $12.42. G15-P35 and P40 had the same medians, although their net results differed in six of the 96 pairs. Every account traded at least once across 1,494 primary replays and 2,925 date omissions.

## Source reuse and checks

Half the paths use seven intact five-session blocks and half use three intact ten-session blocks. We sampled the four sessions before January 1 separately and varied the alignment of the remaining blocks using shorter segments at the beginning or end. Each segment uses consecutive source sessions matching the destination weekdays. Segments never wrap from the end of the source archive to its beginning. Recorded opening gaps follow the previous simulated close. Bid and ask movements, spreads and intervals within days are retained. We rebuild signals with 35 calendar days of prior history.

The same 15 days are reused many times. A ten-session segment can start in only one place for most weekdays. In 22 of the 24 longer paths all three full blocks came from the same ten sessions. Across the 2,016 simulated sessions, December 14 and 15 each appeared 200 times, while December 4 appeared six times. This can amplify individual sessions. Results describe the chosen replays and cannot establish future odds.

All 420 U04 and V04 historical controls matched the archived results. Checks covered submitted lots and brackets, arrival quotes, exposure limits, stop updates and closed balances. Rebuilding only the first half of the first path of each block length reproduced all 36 earlier ledgers. The seed is 2026122743. Each hash identifies the ordered list of source dates. No schedule duplicated a previous quote study. Block zero in the summary pools both lengths.

[Fixed tests](fixed.csv) · [Main trades](trades.csv) · [Timing runs](delay.csv) · [Historical summary](historical-summary.csv) · [Omissions](omissions.csv) · [Omission summary](omission-summary.csv) · [Path summary](summary.csv) · [All paths](paths.csv) · [Source dates](schedule.csv) · [Date frequency](source-counts.csv) · [Overruns](overruns.csv)
