# U04 on resampled MT5 gold quotes

**U04 lost money on the median 42-session path at every risk setting under both timing assumptions.** At the main timing, P35 and P40 each finished ahead in 18 of 48 paths. Only ten and nine, respectively, made money in each 21-session half. Across all 288 accounts the highest closed balance was $1,404.05.

The 48 paths reuse the same three weeks of quotes. They show how results change with order, repeated price movements and execution delay. They cannot establish future odds, simulate shocks missing from the archive or verify live fills.

## How the test works

We generated 48 distinct paths of 42 trading sessions. The 24 odd-numbered paths sample single days. The other 24 use blocks of up to three consecutive recorded sessions, shortened to match weekdays. Each path samples with replacement from just 15 recorded MT5 XAUUSD-STDc sessions, December 4–24, 2026. The synthetic calendar starts December 28 and skips weekends and January 1. Each recorded opening gap follows the previous synthetic close. Intraday price changes, bid/ask spreads and quote intervals are retained. Indicators and signals are rebuilt using 35 calendar days of prior history.

Each account starts at $1,000 with modeled leverage of 1:500. P20 limits one ticket to 2%, combined stop risk to 3% and projected daily losses to 3% at submission. P35 and P40 raise ticket ceilings to 3.5% and 4% respectively, both with 4% combined and daily limits. The second 21 sessions continue from the first half's account state. Both halves must earn positive net USD to count as consistent here.

The main replay uses a 150 ms price check and 250 ms transit. For a sensitivity check, each path gets one alternate schedule with independent delays by minute of 50–300 ms for checks and 100–500 ms for transit. All three profiles share each price path and delay schedule. Dollar figures include spread, fees and slippage.

## Results from $1,000

The first four counts in each row are out of 48 paths. Drawdown measures the fall from peak marked equity. Net results cover all 42 sessions.

| Timing | Profile | First half positive | Second half positive | Both positive | Full period positive | Median net | Worst net | Best net | Median drawdown | Worst drawdown |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Main | P20 | 15 | 17 | 4 | 15 | −49.21 | −182.90 | +150.55 | 12.11% | 20.21% |
| Main | P35 | 19 | 19 | 10 | 18 | −55.41 | −303.59 | +313.10 | 17.40% | 32.14% |
| Main | P40 | 17 | 19 | 9 | 18 | −59.36 | −325.72 | +337.68 | 19.68% | 35.19% |
| Variable | P20 | 12 | 19 | 5 | 9 | −67.98 | −238.91 | +143.34 | 13.75% | 25.82% |
| Variable | P35 | 15 | 21 | 8 | 17 | −58.61 | −316.60 | +312.93 | 18.19% | 32.41% |
| Variable | P40 | 17 | 23 | 11 | 19 | −71.09 | −339.83 | +351.31 | 19.73% | 35.50% |

## Where the results changed

- Across both timing assumptions, 8 paths for P20, 16 for P35 and 17 for P40 finished in profit under each timing. Requiring a profit in each half under each timing reduced these counts to 2, 7 and 8.
- The order of price movements mattered. P40 at main timing had a median loss of $137.26 with single days and $17.83 with blocks. Blocks also give some source dates more chances to appear because they cannot wrap past the archive's end. This comparison combines changes in sequence and source frequency.
- Main drawdown reached 20% in 1 of 48 paths for P20, 16 for P35 and 22 for P40. At each timing, 44 P40 paths had at least one realized ticket loss above 4%. On path 48 with variable delays, the worst loss began at 3.997% planned risk, reached 4.030% at fill and closed at a 4.358% loss when the stop executed beyond its trigger.

All 18 original fixed-setting controls matched the previous U04 quote study. On the first path of each block type we also rebuilt all six accounts using only the first 21 sessions. Earlier trades were unchanged. The seed is 2026122711. Block zero in the summary pools both groups. 

[Summary](summary.csv) · [Account outcomes](paths.csv) · [Source dates](schedule.csv) · [Historical controls](controls.csv) · [Overruns](overruns.csv)
