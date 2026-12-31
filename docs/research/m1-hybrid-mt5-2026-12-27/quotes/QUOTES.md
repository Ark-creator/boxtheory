# Hybrid comparison with U04 and V04 on recorded MT5 gold quotes

**H01 lost money in all 210 historical quote replays and earned a profit on at most 3 of 48 resampled paths at any risk ceiling or timing.** It had lower equity drawdown than U04 in every paired historical comparison. These 210 accounts all used the same recorded 15 sessions.

Each replay began with $1,000 and modeled leverage of 1:500. Ticket risk ceilings were 2% for P20, 3.5% for P35 and 4% for P40. P20 had 3% limits on combined and projected daily losses. P35 and P40 used 4% limits. The rules for the hybrid are described in the [study plan](../PLAN.md). Net results in USD include spread, fees and slippage.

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
| H01-P20 | 13 | -26.55 | 5.22% | 0 | 0 | -37.62 | 5.80% |
| H01-P35 | 13 | -37.48 | 6.28% | 0 | 0 | -43.84 | 7.66% |
| H01-P40 | 13 | -41.23 | 6.65% | 0 | 0 | -47.43 | 8.05% |

In the main H01-P40 replay, 11 trend trades lost $24.77 combined and two swing trades lost $16.46. The combination of adaptive sizing and the 6× limit kept the highest planned ticket risk just below 1%. Only trend trades could trail. Seven stop updates affected two trades. The December 14 short reached its target. The December 22 short opened at 3603.23 with a stop at 3607.81. The stop moved to 3596.91 and the modeled fill at 3597.09 left a $9.77 net profit.

## Resampled paths

Each row has 48 paths of 42 sessions. We replayed the same price paths twice, first with main timing, then with one newly drawn variable schedule per path. The second 21 sessions continue the first half’s balance and loss history. A positive half means net USD above zero for those 21 sessions. The last two columns count paths where the model earned higher net and had lower equity drawdown than the named comparison at the same risk ceiling. An improvement can still be a loss.

| Timing | Model | Positive | Both halves positive | Median net | Worst net | Median drawdown | Worst drawdown | Beat U04 | Beat V04 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Main | U04-P20 | 14 | 3 | -45.01 | -208.15 | 14.16% | 20.91% | - | 0 |
| Main | U04-P35 | 19 | 5 | -24.56 | -306.03 | 19.45% | 31.87% | - | 4 |
| Main | U04-P40 | 18 | 6 | -39.73 | -335.26 | 22.02% | 34.81% | - | 4 |
| Main | V04-P20 | 1 | 0 | -51.18 | -141.16 | 7.05% | 14.70% | 25 | - |
| Main | V04-P35 | 1 | 0 | -68.51 | -182.75 | 8.72% | 19.09% | 18 | - |
| Main | V04-P40 | 1 | 0 | -71.27 | -190.35 | 8.91% | 19.92% | 20 | - |
| Main | H01-P20 | 2 | 0 | -69.80 | -140.99 | 9.16% | 15.22% | 19 | 8 |
| Main | H01-P35 | 3 | 1 | -69.69 | -159.97 | 10.16% | 18.09% | 18 | 19 |
| Main | H01-P40 | 3 | 0 | -71.40 | -166.81 | 10.49% | 18.82% | 19 | 19 |
| Variable | U04-P20 | 7 | 2 | -50.85 | -246.09 | 15.19% | 24.71% | - | 2 |
| Variable | U04-P35 | 12 | 3 | -60.99 | -307.70 | 21.05% | 31.69% | - | 3 |
| Variable | U04-P40 | 13 | 3 | -69.15 | -343.51 | 23.73% | 34.51% | - | 4 |
| Variable | V04-P20 | 1 | 0 | -51.72 | -132.68 | 7.40% | 14.40% | 30 | - |
| Variable | V04-P35 | 1 | 0 | -75.65 | -192.41 | 9.19% | 20.87% | 23 | - |
| Variable | V04-P40 | 1 | 0 | -79.09 | -193.31 | 9.39% | 20.96% | 24 | - |
| Variable | H01-P20 | 1 | 1 | -83.15 | -170.44 | 10.08% | 19.06% | 22 | 4 |
| Variable | H01-P35 | 2 | 1 | -82.01 | -204.47 | 10.96% | 23.51% | 24 | 17 |
| Variable | H01-P40 | 3 | 1 | -81.85 | -196.60 | 11.26% | 22.88% | 26 | 18 |

At the 3.5% ceiling, H01 cut median drawdown from U04’s 19.45% to 10.16% under main timing. It also reduced the profitable path count from 19 to 3. Compared with V04, H01 had higher median drawdown and a larger median loss. Only one H01-P35 path had positive net in both halves under both timings. No H01-P20 or H01-P40 path did.

The trend trades accounted for most of the H01-P35 losses. At main timing, trend trades had positive net in 2 of the 48 paths and a median result of −$65.40. Swing trades had positive net in 22 paths and a median of −$8.05. With variable delays, the corresponding medians were −$71.44 and −$6.68. These are separate medians from trades sharing a single account. Removing either branch would also change later sizing and eligibility.

Across all H01 simulations, the highest closed balance was $1,057.97 and the largest realized loss per ticket was 1.44%. No model produced positive median net at either timing.

## Construction and limits

We sampled the 15 recorded quote days with replacement. Each source day has the same weekday as its simulated date. Half the paths use single days and half use up to three consecutive sessions at a time. Blocks cannot wrap past the archive end, so their source frequencies differ. We preserved each recorded opening gap relative to the previous simulated close, intraday price changes, spreads and quote timing. Each path starts with 35 calendar days of prior history and recalculates all indicators. The simulated calendar runs from December 28 to February 24, omitting weekends and January 1.

These are new sequences of previously seen data. Repetition can amplify unusual trading days. None of the counts estimates future odds or measures actual broker latency. The tests ran offline with terminal SDK imports and network connections blocked.

The selection was fixed before quote testing. All 420 historical U04 and V04 controls matched prior results. We checked frozen orders, account reconciliation, the 6× gross position limit for V04 and the hybrid and stop direction. Rebuilding the first 21 sessions alone reproduced all 36 account ledgers checked on the first path of each block type. The path seed is 2026122723. Block zero in the summary pools both methods.

[Fixed results](fixed.csv) · [Main trades](trades.csv) · [Timing runs](delay.csv) · [Historical summary](historical-summary.csv) · [Path summary](summary.csv) · [All paths](paths.csv) · [Source dates](schedule.csv) · [Overruns](overruns.csv)
