# G15D4 entry filters on recorded gold quotes

**All five candidates lost money in every timing test at both cost levels.** E03, the rapid reversal filter, had the smallest median loss among the five. At standard costs it lost $14.20 versus G15D4’s $13.91. At higher costs it lost $17.89 versus $18.67. Combining the filters increased losses.

The latest verified local XAUUSD-STDc export ends December 24, 2026 at 20:44:59.931 broker time. The offline replay used 6,416,280 recorded quotes covering 15 sessions from December 4–24. Different delays repeat the same market history and cannot establish the probability of a future profit.

## Accounts and execution

The [study plan](../PLAN.md) kept each P35 account at $1,000 with modeled leverage of 1:500. Planned risk was limited to 3.5% per ticket, 4% across open positions and 4% per day. Gross position value at submission could reach four times the smaller of balance and equity, subject to the existing reductions. E01 blocks entries against a trend, E02 filters entries inside a range and E03 checks rapid reversals. E04 and E05 use all three filters. E05 and GJ4 retain the original stop on sustained directional entries.

Main timing allowed a 150 ms check and 250 ms transit. The 64 variable schedules used identical 50–300 ms checks and 100–500 ms transit delays by minute across models and costs. Observed spreads were retained throughout. The higher cost scenario doubled standard slippage of $0.10 per fill and the $0.07 round-trip fee per ounce. Net figures are US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | G15D4 | 18 | -12.06 | 2.79% | 0 | -13.91 | 2.85% |
| Standard | GJ4 | 18 | -11.93 | 2.79% | 0 | -13.73 | 2.84% |
| Standard | E01 | 17 | -19.44 | 2.83% | 0 | -20.49 | 3.18% |
| Standard | E02 | 15 | -20.71 | 3.13% | 0 | -22.83 | 4.07% |
| Standard | E03 | 17 | -13.64 | 2.80% | 0 | -14.20 | 2.84% |
| Standard | E04 | 13 | -29.49 | 3.75% | 0 | -29.66 | 3.79% |
| Standard | E05 | 13 | -29.37 | 3.74% | 0 | -29.54 | 3.78% |
| Higher | G15D4 | 12 | -17.53 | 1.91% | 0 | -18.67 | 2.79% |
| Higher | GJ4 | 12 | -17.47 | 1.91% | 0 | -18.61 | 2.79% |
| Higher | E01 | 11 | -24.79 | 2.60% | 0 | -25.49 | 2.80% |
| Higher | E02 | 10 | -17.05 | 1.99% | 0 | -18.06 | 2.73% |
| Higher | E03 | 10 | -16.79 | 1.92% | 0 | -17.89 | 2.66% |
| Higher | E04 | 8 | -24.83 | 2.54% | 0 | -25.05 | 2.74% |
| Higher | E05 | 8 | -24.77 | 2.54% | 0 | -24.99 | 2.73% |

## Which trades did the filters block?

At main timing, E01 through E04 are paired with G15D4 and E05 with GJ4. The first count includes every proposal stopped by a new filter. Only [entries that the comparison account actually filled](blocked.csv) have an observed gain or loss to attribute to that filter. The direct effect adds losses avoided and subtracts missed gains. Other effects include changes in later fills, position sizes and exits.

| Cost | Model | Proposals rejected | Losing trades avoided | Winners missed | Direct effect | Other effects | Total change |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | E01 | 3 | 0 | 1 | -7.48 | 0.10 | -7.38 |
| Standard | E02 | 13 | 4 | 1 | 1.45 | -10.10 | -8.65 |
| Standard | E03 | 3 | 0 | 1 | -1.47 | -0.11 | -1.58 |
| Standard | E04 | 18 | 4 | 3 | -7.50 | -9.94 | -17.44 |
| Standard | E05 | 18 | 4 | 3 | -7.50 | -9.94 | -17.44 |
| Higher | E01 | 3 | 0 | 1 | -7.33 | 0.07 | -7.26 |
| Higher | E02 | 6 | 1 | 1 | 0.62 | -0.13 | 0.49 |
| Higher | E03 | 2 | 1 | 1 | 0.74 | 0.00 | 0.74 |
| Higher | E04 | 10 | 1 | 3 | -7.37 | 0.07 | -7.30 |
| Higher | E05 | 10 | 1 | 3 | -7.37 | 0.07 | -7.30 |

- **E01** blocked a profitable buy on December 23 at 16:02. That trade earned $7.48 in G15D4 at standard costs. The same trade appeared in 58 of the 64 variable schedules.
- **E02** avoided four losses and missed a winner at standard costs. It saved $1.45 directly, then took two later trades that the comparison account’s daily checks blocked. A December 21 sell at 14:32 and a December 24 buy at 17:05 lost $10.02 together. E02 finished $8.65 behind G15D4 after accounting for changes in other positions.
- **E03** missed the December 8 buy at 11:45, a $1.47 winner at standard costs. E03 beat G15D4 on net in two of 64 variable schedules at standard costs and all 64 at higher costs. Its median paired improvement at higher costs was $0.79.
- **E04** rejected 18 proposals at standard costs. Seven would have filled in G15D4. The four losing trades cost $3.19 together and the three winners earned $10.69. Missing those trades cost $7.50 net. Later changes cost another $9.94.
- **E05 versus E04** changed the exit of one repeated sell, opened December 22 at 17:53. Holding to expiry instead of closing at the trailing stop improved net by a median $0.12 at standard costs and $0.06 at higher costs. All 130 paired tests reused that entry.

## Checks

All 260 previously recorded control outcomes matched. We verified 910 accounts and 780 comparisons, rebuilt the filter conditions from completed candles and checked submitted lot sizes, recorded entry quotes, stop and target prices, trailing updates and balances. The largest single loss was 0.84%. No account exceeded its risk ceilings at fill or in realized losses on this sample.

[Main runs](fixed.csv) · [Timing runs](delay.csv) · [Summary](historical-summary.csv) · [Paired comparisons](matched.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Changed exits](changed-exits.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
