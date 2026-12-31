# U04 and V04 on recorded MT5 gold quotes

**V04 reduced drawdown but lost money in every one of its 210 historical quote replays.** These reuse one market sequence under different timing, cost and risk assumptions. Neither model earned a positive median on the new 42-session paths at any ticket ceiling. V04 therefore fails the study’s quote profitability requirement.

Each replay began with $1,000 and modeled leverage of 1:500. Ticket risk ceilings were 2% for P20, 3.5% for P35 and 4% for P40. P20 had 3% limits on combined and projected daily losses. P35 and P40 used 4% limits. The selected V04 variant required ATR to cover at least twice modeled entry and exit costs, required both confirmation candles, and activated its trailing stop at 1.75 times the original stop distance with two ATRs of spacing. The [study plan](../PLAN.md) describes all six changes. Net results in USD include spread, fees and slippage.

## December replay

The same 15 recorded XAUUSD-STDc sessions from December 4–24, 2026 were used in each replay. The main setting checks the quote after 150 ms and allows 250 ms for transit. The other fixed settings use a 50 or 300 ms check, an additional 150 ms on refreshed orders, double modeled fees and slippage, or zero latency. The 64 alternate schedules use independent delays of 50–300 ms for each minute's check and 100–500 ms for transit, paired across all strategies.

| Model | Main trades | Main net | Main drawdown | Fixed positive / 6 | Variable positive / 64 | Variable median net | Variable worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| U04-P20 | 17 | -46.82 | 8.47% | 0 | 2 | -51.10 | 10.80% |
| U04-P35 | 12 | 50.91 | 10.79% | 1 | 25 | -23.07 | 14.17% |
| U04-P40 | 11 | 68.25 | 12.24% | 1 | 25 | -16.81 | 16.02% |
| V04-P20 | 11 | -36.26 | 5.08% | 0 | 0 | -36.18 | 5.12% |
| V04-P35 | 11 | -42.12 | 6.32% | 0 | 0 | -42.44 | 6.82% |
| V04-P40 | 11 | -44.14 | 6.51% | 0 | 0 | -44.27 | 7.25% |

The main V04-P40 replay reduced peak planned ticket risk from U04-P40's 4.00% to 1.14%. The December 14 short was the only trade with a moving stop in each V04 main account. Its stop tightened four times and the trade ultimately closed at its target.

## Resampled paths

Each row has 48 paths of 42 sessions. We replayed the same price paths twice, first with main timing, then with one newly drawn variable schedule per path. The second 21 sessions continue the first half’s balance and loss history. A positive half means net USD above zero for those 21 sessions. The last column counts paths with higher net profit and lower equity drawdown than U04 at the same risk ceiling.

| Timing | Model | Positive | Both halves positive | Median net | Worst net | Median drawdown | Worst drawdown | Beat U04 on both |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Main | U04-P20 | 12 | 7 | -53.69 | -182.82 | 13.38% | 22.54% | - |
| Main | U04-P35 | 16 | 7 | -47.48 | -266.66 | 18.23% | 29.51% | - |
| Main | U04-P40 | 17 | 7 | -51.59 | -289.56 | 20.43% | 32.09% | - |
| Main | V04-P20 | 3 | 0 | -49.45 | -122.32 | 6.99% | 14.55% | 26 |
| Main | V04-P35 | 2 | 1 | -64.41 | -165.81 | 8.23% | 19.61% | 18 |
| Main | V04-P40 | 3 | 1 | -67.09 | -175.39 | 8.47% | 20.62% | 18 |
| Variable | U04-P20 | 11 | 6 | -79.99 | -217.16 | 14.46% | 24.73% | - |
| Variable | U04-P35 | 13 | 6 | -49.68 | -260.26 | 18.34% | 28.82% | - |
| Variable | U04-P40 | 16 | 7 | -39.55 | -292.18 | 20.87% | 32.26% | - |
| Variable | V04-P20 | 2 | 1 | -53.02 | -116.93 | 7.59% | 13.76% | 29 |
| Variable | V04-P35 | 2 | 1 | -70.67 | -180.40 | 9.12% | 21.02% | 18 |
| Variable | V04-P40 | 2 | 1 | -69.47 | -195.07 | 9.30% | 22.51% | 19 |

The new rules reduced the size of both gains and losses. At the 4% ceiling with main timing, V04 lowered median drawdown from 20.43% to 8.47%. Median trades fell from 38.5 to 25.5. The best path earned $44.32 versus $417.74 for U04. The worst path lost $175.39 versus $289.56 for U04. This compares the complete rule sets and cannot attribute the changes to one rule alone.

At each risk ceiling just two of V04’s 48 paths finished profitable under both timing settings. Requiring both halves to make money under both timings left zero paths at P20 and one each at P35 and P40. Across the simulated paths the largest realized ticket loss was 1.37% for V04 and 4.36% for U04. The highest closed balances were $1,056.24 for V04 and $1,432.23 for U04.

## Construction and limits

We sampled the 15 recorded quote days with replacement. Each source day has the same weekday as its simulated date. Half the paths use single days and half use up to three consecutive sessions at a time. Blocks cannot wrap past the archive end, so their source frequencies differ. We preserved each recorded opening gap relative to the previous simulated close, intraday price changes, spreads and quote timing. Each path starts with 35 calendar days of prior history and recalculates all indicators. The simulated calendar runs from December 28 to February 24, omitting weekends and January 1.

These are new sequences of previously seen data. Repetition can amplify unusual trading days. None of the counts estimates future odds or measures actual broker latency. The tests ran offline.

The selection was fixed before quote testing. All 210 original historical controls matched prior results. We checked frozen orders, account reconciliation, the new 6× gross position limit and stop direction. Rebuilding the first 21 sessions alone reproduced all 24 account ledgers checked on the first path of each block type. The path seed is 2026122717. Block zero in the summary pools both methods.

[Fixed results](fixed.csv) · [Main trades](trades.csv) · [Timing runs](delay.csv) · [Historical summary](historical-summary.csv) · [Path summary](summary.csv) · [All paths](paths.csv) · [Source dates](schedule.csv) · [Overruns](overruns.csv)
