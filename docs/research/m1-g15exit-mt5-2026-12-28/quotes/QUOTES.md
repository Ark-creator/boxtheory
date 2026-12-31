# G15D4 sizing and trailing stops on recorded gold quotes

**GJ4, G48 and GJ48 each lost money in all 130 replays.** Switching to J18 trailing reduced the loss slightly. Every changed exit in the two direct trailing comparisons came from one December 22 trade. Raising the exposure limit from 4× to 4.8× increased drawdown in every replay.

The latest verified XAUUSD-STDc export ends December 24, 2026 at 20:44:59.931 broker time. No later verified demo capture was available. We replayed 6,416,280 saved bid and ask quotes covering 15 sessions from December 4–24. Reusing these prices with different delays tests execution sensitivity. The 64 schedules do not represent 64 independent market periods.

## Results on $1,000

All accounts used P35 with 1:500 modeled leverage, a 3.5% maximum planned risk per ticket, and 4% combined and daily budgets. As specified in the [study plan](../PLAN.md), G15D4 and G48 may tighten every stop while GJ4 and GJ48 keep the original stop during sustained directional moves. G15D4 and GJ4 allow gross position value up to four times the smaller of balance and equity. G48 and GJ48 raise the maximum to 4.8 times that amount.

Main timing allowed a 150 ms check and 250 ms transit. The 64 variable schedules shared 50–300 ms checks and 100–500 ms transit delays by minute across the seven models. Both cost levels retained observed spreads. The higher cost scenario doubled standard slippage of $0.10 per fill and a $0.07 round-trip fee per ounce. Net figures are US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | G15D4 | 18 | -12.06 | 2.79% | 0 | -13.91 | 2.85% |
| Standard | J18 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | F48 | 17 | -11.70 | 4.19% | 0 | -15.21 | 5.52% |
| Standard | U04 | 12 | 50.91 | 10.79% | 25 | -23.07 | 14.17% |
| Standard | GJ4 | 18 | -11.93 | 2.79% | 0 | -13.73 | 2.84% |
| Standard | G48 | 18 | -14.60 | 3.34% | 0 | -17.08 | 3.78% |
| Standard | GJ48 | 18 | -14.45 | 3.34% | 0 | -16.93 | 3.78% |
| Higher | G15D4 | 12 | -17.53 | 1.91% | 0 | -18.67 | 2.79% |
| Higher | J18 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | F48 | 17 | -17.57 | 4.43% | 0 | -18.04 | 5.12% |
| Higher | U04 | 16 | -127.84 | 14.72% | 0 | -127.57 | 16.84% |
| Higher | GJ4 | 12 | -17.47 | 1.91% | 0 | -18.61 | 2.79% |
| Higher | G48 | 12 | -21.25 | 2.30% | 0 | -22.28 | 3.35% |
| Higher | GJ48 | 12 | -21.18 | 2.30% | 0 | -22.24 | 3.35% |

## Separate effects of exits and position size

Counts below compare identical timing schedules at the same cost. The last two columns show the median of the 64 paired differences in dollars and drawdown percentage points.

| Cost | Change | Higher net | Equal net | Lower drawdown | Median net difference | Median drawdown change |
|---|---|---:|---:|---:|---:|---:|
| Standard | G15D4 to GJ4 | 62 | 2 | 6 | 0.12 | 0.00 |
| Standard | G48 to GJ48 | 54 | 10 | 4 | 0.15 | 0.00 |
| Standard | G15D4 to G48 | 2 | 0 | 0 | -2.69 | 0.55 |
| Standard | GJ4 to GJ48 | 2 | 0 | 0 | -2.66 | 0.55 |
| Higher | G15D4 to GJ4 | 64 | 0 | 8 | 0.06 | 0.00 |
| Higher | G48 to GJ48 | 64 | 0 | 8 | 0.07 | 0.00 |
| Higher | G15D4 to G48 | 0 | 0 | 0 | -3.69 | 0.41 |
| Higher | GJ4 to GJ48 | 0 | 0 | 0 | -3.68 | 0.41 |

At 17:53 on December 22, G15D4 opened a sell. With standard costs and main timing its trailing stop closed the trade for $3.2778. GJ4 held the same entry until expiry for $3.4020. This added $0.1242. At higher costs the difference was $0.0621. The same entry accounts for all changed exits when comparing GJ48 with G48. The occasional change in later lot sizes reflects the resulting balance difference.

GJ4 earned more than G15D4 in 128 of the 130 paired tests, tying twice. This repeated result depends on the same historical opportunity. Increasing the limit to 4.8× lowered net in 128 of 130 replays with either trailing policy.

## Checks and limitations

All 520 available control outcomes matched for the selected timing and cost scenarios. We verified all 910 accounts, including the submitted sizes, risk reductions, gross limits, bid and ask quotes at submission and arrival, stop updates and closed balances. The largest single loss across the four G15D4-based models was 1.01%. U04 reached 3.56% on one trade and 4.023% in cumulative closed losses during a session. Planned risk limits did not guarantee those limits after execution.

The [matched comparisons](matched.csv) separate exit changes at the original number of lots, changes in size valued at the new per-lot result and trades unique to either model. We matched orders by opening minute, direction, entry time and price, initial stop and target. This accounts for the difference in net result while retaining any effect of an earlier trade on later decisions.

[Main runs](fixed.csv) · [Timing runs](delay.csv) · [Summary](historical-summary.csv) · [Main trades](trades.csv) · [Changed exits](changed-exits.csv) · [Decisions](decisions.csv) · [Risk by account](risk.csv) · [Overruns](overruns.csv)
