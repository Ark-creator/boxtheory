# U04 blend study on archived MT5 quotes

**J12 lost money at every risk tier on the recorded prices and on all 48 resampled paths.** The 3.5% version lost $32.04 over the 15 recorded sessions, and its median loss over 42 resampled sessions was $73.97 at main timing. G15D4 reduced losses and drawdown more consistently. All three models with a gross position limit lost money on the resampled prices at both timings.

The last XAUUSD-STDc quote in the verified local export was December 24 at 20:44:59.931 broker time. No new verified capture was available. The tests use 15 recorded sessions from December 4–24, 2026. The offline script blocks socket connections and imports of the trading SDK.

Each simulated account starts at $1,000 with 1:500 modeled leverage. The maximum ticket risk at submission is 2% for P20, 3.5% for P35 and 4% for P40. P20 has 3% combined and daily loss budgets. The other two profiles have 4% budgets. See the [study plan](../PLAN.md) for the sizing rules. U04 retains its original sizing. G15, G15D4 and J12 limit total position value at order time to four times the sizing basis or less. Dollar figures are net of spread, fees and modeled slippage. Drawdown measures the decline from peak equity.

## Recorded quote sequence

Main timing allows 150 ms for the price check and 250 ms for transit. The five other settings use a 50 or 300 ms check, an extra 150 ms on refreshed requests, doubled slippage and fees, or no delays. The 64 variable schedules pair independent 50–300 ms checks and 100–500 ms transit times by minute across all 12 accounts. Each test uses the same recorded prices.

| Model | Main trades | Main net | Main drawdown | Fixed positive / 6 | Variable positive / 64 | Variable median net | Variable worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 17 | -46.82 | 8.47% | 0 | 2 | -51.10 | 10.80% |
| U04-P35 | 12 | 50.91 | 10.79% | 1 | 25 | -23.07 | 14.17% |
| U04-P40 | 11 | 68.25 | 12.24% | 1 | 25 | -16.81 | 16.02% |
| G15-P20 | 11 | -30.27 | 3.91% | 0 | 0 | -30.38 | 3.95% |
| G15-P35 | 11 | -34.05 | 4.28% | 0 | 0 | -33.98 | 4.33% |
| G15-P40 | 11 | -34.05 | 4.28% | 0 | 0 | -33.98 | 4.33% |
| G15D4-P20 | 18 | -12.18 | 2.79% | 0 | 0 | -13.99 | 2.86% |
| G15D4-P35 | 18 | -12.06 | 2.79% | 0 | 0 | -13.91 | 2.85% |
| G15D4-P40 | 18 | -12.06 | 2.79% | 0 | 0 | -13.91 | 2.85% |
| J12-P20 | 12 | -25.88 | 3.48% | 0 | 0 | -28.12 | 4.20% |
| J12-P35 | 12 | -32.04 | 4.09% | 0 | 0 | -32.19 | 4.12% |
| J12-P40 | 12 | -32.04 | 4.09% | 0 | 0 | -32.19 | 4.12% |

J12-P35 traded on six sessions, winning twice in 12 trades at main timing. Seven drive entries lost $16.57 in total, three mixed lost $9.58, one shock lost $3.28 and one swing lost $2.61. Each group lost money in all 64 variable schedules. Five positions qualified for potential trailing at main timing, yet no stop tightened at main timing or under the 64 variable delays. Peak planned ticket risk at main timing was 0.76% because the rules also restricted gross position value.

J12-P35 had higher net and lower drawdown than G15-P35 in 40 of the 64 variable schedules. G15D4-P35 had higher net and lower drawdown than J12-P35 in all 64. Equal P35 and P40 results for J12 at main and variable timing reflect the tighter limits on position size.

## Dependence on individual sessions

Each P35 replay skipped entries on one recorded date, kept the quotes in the indicator history and recomputed subsequent positions and account state. We tested each of the 15 omissions with main timing and all 64 variable schedules.

| Model | Timing | Worst date to skip | Net | Best date to skip | Net | Positive / 15 |
|---|---|---|---:|---|---:|---:|
| U04-P35 | Main | 2026-12-14 | -40.82 | 2026-12-24 | 93.70 | 12 |
| U04-P35 | Variable median | 2026-12-23 | -82.19 | 2026-12-11 | 50.58 | 4 |
| G15-P35 | Main | 2026-12-14 | -39.65 | 2026-12-21 | -20.20 | 0 |
| G15-P35 | Variable median | 2026-12-14 | -39.50 | 2026-12-21 | -20.15 | 0 |
| G15D4-P35 | Main | 2026-12-14 | -17.69 | 2026-12-21 | -5.78 | 0 |
| G15D4-P35 | Variable median | 2026-12-23 | -18.74 | 2026-12-21 | -7.55 | 0 |
| J12-P35 | Main | 2026-12-14 | -37.54 | 2026-12-21 | -18.05 | 0 |
| J12-P35 | Variable median | 2026-12-14 | -37.44 | 2026-12-21 | -18.23 | 0 |

J12-P35, G15-P35 and G15D4-P35 each lost in all 975 omission tests. Skipping entries on December 21 helped J12-P35 the most, but it still lost $18.05 at main timing and a median $18.23 under variable delays. U04-P35 was profitable in 428 of 975 tests. The last column counts omitted dates with positive main net or a positive median over the 64 variable schedules.

## Balanced resamples

Each row covers 48 distinct 42-session sequences. We reused each price sequence with main timing and with one new variable schedule shared by all models. Account state carries forward after session 21. “Both halves positive” requires positive net in both halves. The last two columns count paths with higher net and lower equity drawdown than the named model at the same ticket ceiling. A higher net can still mean a loss.

| Timing | Model | Positive | Both halves positive | Median net | Worst net | Median drawdown | Worst drawdown | Beat G15 | Beat G15D4 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Main | U04-P20 | 4 | 0 | -131.09 | -214.79 | 16.96% | 23.47% | 0 | 0 |
| Main | U04-P35 | 4 | 0 | -132.97 | -267.23 | 20.92% | 29.92% | 0 | 0 |
| Main | U04-P40 | 4 | 1 | -128.32 | -284.71 | 22.17% | 32.35% | 0 | 0 |
| Main | G15-P20 | 0 | 0 | -69.05 | -81.08 | 7.39% | 8.82% | - | 0 |
| Main | G15-P35 | 0 | 0 | -73.56 | -90.23 | 8.02% | 9.69% | - | 0 |
| Main | G15-P40 | 0 | 0 | -73.30 | -89.70 | 8.00% | 9.64% | - | 0 |
| Main | G15D4-P20 | 0 | 0 | -44.65 | -59.52 | 5.35% | 6.92% | 48 | - |
| Main | G15D4-P35 | 0 | 0 | -44.99 | -60.70 | 5.43% | 7.30% | 48 | - |
| Main | G15D4-P40 | 0 | 0 | -45.01 | -60.70 | 5.43% | 7.30% | 48 | - |
| Main | J12-P20 | 0 | 0 | -66.80 | -77.32 | 7.30% | 8.53% | 27 | 0 |
| Main | J12-P35 | 0 | 0 | -73.97 | -86.91 | 8.04% | 9.65% | 13 | 0 |
| Main | J12-P40 | 0 | 0 | -73.89 | -86.53 | 8.04% | 9.64% | 13 | 0 |
| Variable | U04-P20 | 1 | 0 | -148.20 | -242.68 | 18.45% | 26.05% | 0 | 0 |
| Variable | U04-P35 | 3 | 1 | -134.92 | -308.43 | 21.60% | 32.22% | 0 | 0 |
| Variable | U04-P40 | 5 | 3 | -117.21 | -309.57 | 22.71% | 34.47% | 0 | 0 |
| Variable | G15-P20 | 0 | 0 | -67.92 | -82.11 | 7.28% | 8.89% | - | 0 |
| Variable | G15-P35 | 0 | 0 | -72.39 | -89.10 | 7.82% | 9.63% | - | 0 |
| Variable | G15-P40 | 0 | 0 | -72.24 | -88.99 | 7.81% | 9.60% | - | 0 |
| Variable | G15D4-P20 | 0 | 0 | -47.64 | -65.48 | 5.50% | 7.05% | 48 | - |
| Variable | G15D4-P35 | 0 | 0 | -46.96 | -68.00 | 5.64% | 7.54% | 48 | - |
| Variable | G15D4-P40 | 0 | 0 | -46.91 | -68.00 | 5.64% | 7.54% | 48 | - |
| Variable | J12-P20 | 0 | 0 | -67.75 | -87.70 | 7.41% | 9.02% | 13 | 0 |
| Variable | J12-P35 | 0 | 0 | -73.83 | -86.78 | 8.01% | 9.59% | 8 | 0 |
| Variable | J12-P40 | 0 | 0 | -73.65 | -86.40 | 8.01% | 9.56% | 8 | 0 |

J12 lost money in each 21-session half at all three risk ceilings under both timing assumptions. At P35, J12 took a median 38 trades with main timing and 40 with variable timing. Drive entries contributed a median loss of $43.02 and $43.77 respectively. Drive and swing entries each lost money across all 48 paths at both timings. The trailing stop tightened on eight tickets across seven main paths and six tickets across five variable paths.

J12-P35 reduced drawdown relative to U04-P35 on every path and also improved net in 39 main and 36 variable runs. G15D4-P35 achieved higher net and lower drawdown than J12-P35 on every path with either timing. None of the 1,152 resampled accounts reached a $4,000 closed balance. U04-P40 lost as much as 4.36% on a single trade after execution, despite a 4% planned limit. The largest single J12 trade loss across the resamples was 0.84%.

## Source reuse and checks

Each path draws every source date at least once and at most four times. We sampled six full Friday–Thursday windows per path, with four-session segments before the New Year holiday, after it and at the end. Half of the paths use intact five-session windows. The other half split each window into three- and two-session segments drawn from different weeks. We excluded adjacent identical five-session windows. Each segment uses consecutive source sessions matching the destination weekdays. Segments never wrap from the end of the source archive to its beginning. Recorded opening gaps follow the previous simulated close. Bid and ask movements, spreads and intervals within days are retained. We rebuild signals with 35 calendar days of prior history.

Rotating the matching source week in groups of three paths gives each date the same weight as others on its weekday. Across all 2,016 simulated sessions, each Monday, Tuesday or Wednesday appears 144 times, each Thursday 128 times and each Friday 112 times. This limits concentration on one source day but reuses only three weeks of data. A sequence’s uniqueness does not make it independent. Results describe the chosen replays and cannot establish future odds.

All 420 U04 and G15 historical controls plus 65 G15D4-P35 diagnostic controls matched the archived results. Checks covered submitted lots and brackets, arrival quotes, exposure limits, stop updates and closed balances. Rebuilding only the first half of the first path of each block length reproduced all 48 earlier ledgers. The seed is 2026122759. Each hash identifies the ordered list of source dates. No schedule duplicated a previous quote study. Block zero in the summary pools both lengths.

[Fixed tests](fixed.csv) · [Main trades](trades.csv) · [Timing runs](delay.csv) · [Historical summary](historical-summary.csv) · [Omissions](omissions.csv) · [Omission summary](omission-summary.csv) · [Path summary](summary.csv) · [All paths](paths.csv) · [Source dates](schedule.csv) · [Date frequency](source-counts.csv) · [Overruns](overruns.csv)
