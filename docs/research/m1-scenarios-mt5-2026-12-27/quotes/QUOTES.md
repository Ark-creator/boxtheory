# Quote scenarios for S06 and P12

**No simulated account turned $1,000 into $4,000.** A tighter quote refresh helped in the main simulation, but its results varied with timing. Even the strongest combination, P12/E3, lost $18.91 on the original 15-session sequence at the main timing.

## Same paths for all four accounts

These are ending balances after modeled costs. The drawdown column gives the largest peak-to-trough equity decline across the 24 paths. Profit counts are scenario counts. Each 21-session result uses the start of its corresponding 42-session path.

| Model | Profitable after 21 | Median after 21 | Profitable after 42 | Median after 42 | 42-session range | Worst drawdown over 42 |
|---|---:|---:|---:|---:|---:|---:|
| S06/E0 | 8/24 | $965.46 | 8/24 | $951.60 | $846.46–$1,248.69 | 19.66% |
| P12/E0 | 8/24 | $966.87 | 6/24 | $970.20 | $855.92–$1,243.27 | 19.69% |
| S06/E3 | 18/24 | $1,052.02 | 23/24 | $1,135.95 | $993.60–$1,434.27 | 14.65% |
| P12/E3 | 18/24 | $1,054.51 | 24/24 | $1,146.75 | $1,007.02–$1,436.90 | 14.03% |

For P12/E3, six of the 24 scenarios lost money over 21 sessions. The worst ended at $908.58. Doubling slippage and fees reduced its profitable 42-session count to 20/24 and median ending balance to $1,075.49.

## Timing sensitivity

After seeing the main results, we replayed the same 42-session paths with other price-check timings. Transmission stayed at 250 ms and charges stayed at the base level. Changing the check time changes which orders qualify for a price refresh and which trades open.

| Initial check | Further check on refreshed requests | S06/E3 profitable | S06/E3 median | P12/E3 profitable | P12/E3 median |
|---|---|---:|---:|---:|---:|
| 50 ms | None | 4/24 | $897.33 | 4/24 | $916.38 |
| 150 ms | None | 23/24 | $1,135.95 | 24/24 | $1,146.75 |
| 150 ms | 150 ms | 19/24 | $1,087.09 | 20/24 | $1,091.96 |
| 300 ms | None | 4/24 | $942.61 | 4/24 | $946.60 |

**The 24 positive P12/E3 outcomes depended on one assumed timing.** At 300 ms the worst P12/E3 scenario ended at $819.64, with the largest equity drawdown across scenarios reaching 21.43%. The simulations give no reliable reason to choose a 150 ms delay for real orders.

## How the simulation works

- The same 6,416,280 MT5 XAUUSD-STDc quotes from December 4–24, 2026 supply just **three distinct days per weekday**. The first 12 paths resample whole days by weekday. The other 12 use consecutive blocks of up to three sessions with the same weekday alignment. All draws use replacement and seed 20261227. The synthetic sessions span December 28 through February 24 on a weekday calendar excluding January 1. The 21 and 42 sessions approximate one and two months.
- Each sampled day preserves its recorded opening gap from the previous source close, intraday moves, bid/ask spreads and quote intervals. The simulation translates quotes and candles by the same amount to carry the new price level forward. Completed history through December 24 initializes indicators. Signals and position sizes are recalculated on the new sequence. The 21-session signals were checked independently after removing all later data.
- Each account starts at $1,000 with modeled 1:500 leverage, the original 2% maximum planned ticket risk, and 3% combined and daily entry budgets. S06 carries its loss streak and P12 carries at most one loss across sessions. Both retain the running balance. E3 halves E0's permitted quote change on a single order refresh. P12/E3 is exploratory. The goal tracks realized balance after each exit and at horizon end.
- Main assumptions are a 150 ms price check, 250 ms transmission, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. The stress doubles fees and slippage. Original S06/E0, S06/E3 and P12/E0 net results matched the archived controls at both cost levels.

These scenarios repeat the same quote patterns and execution conditions used to investigate E3. They cannot establish future odds, cover all possible market regimes or supply independent forward evidence. Actual broker timing is unknown. All replays were offline.

[Scenario totals](summary.csv) · [Individual paths](paths.csv) · [Source days](schedule.csv) · [December controls](controls.csv) · [Timing totals](timing-summary.csv) · [Timing paths](timing.csv)

To reproduce with the existing private archives, run `scripts/research/m1_scenarios_quotes.py` followed by `scripts/research/m1_scenarios_quotes_timing.py` in the project Python environment.
