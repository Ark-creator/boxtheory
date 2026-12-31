# Gold M1 entry study · 26 December 2026

This plan fixes the ten variations and one monthly selection rule before replaying them. The earlier L21 results and trade breakdowns on these same dates informed the design, especially the time and direction restrictions. All evidence is exploratory. No untouched holdout is available.

Keep the same XAUUSD-STDc L21 signals, sizing and management. Apply each filter after regular entries take priority over simultaneous breakouts. Simulate the resulting book again from scratch. All clocks below use broker labels. Regular entries include confirmed pullbacks and failed breaks. Breakouts require a closed M1 impulse through the prior 30-minute range and completed M5 and M15 confirmation. Each version can use regular buys and sells except the breakout-only case, which can take breakout buys and sells.

| ID | Entry rule |
|---|---|
| L21 | Unfiltered control |
| F01 | Regular signals only |
| F02 | Confirmed breakouts only |
| F03 | Allow breakouts from 14:00 onward |
| F04 | Keep sell breakouts only |
| F05 | Require the last completed M30 body to agree with the breakout |
| F06 | Require the M1 SMA25, 50, 100 and 200 to be ordered in the breakout direction at the close preceding the impulse |
| F07 | Reject a breakout if the impulse close is over 3 ATR beyond the preceding SMA25 in its direction |
| F08 | Require impulse quote activity at least equal to the prior 30-minute median, excluding the impulse |
| F09 | Require the estimated $0.49 per ounce friction to be at most 20% of ATR14 on breakouts |
| F10 | Permit sell breakouts from 14:00 onward only |

F03 through F10 retain all regular signals. F09 uses the same reference estimate on every feed and stress case, with actual simulation costs applied separately. Thresholds are fixed. No tuning by month after viewing results.

## Monthly choice WF1

At each month start from February to December 2026, compare L21 and F01–F10 over exactly the preceding 60 eligible sessions. Include zero-trade sessions. Use independent, continuously simulated base and doubled slippage plus fee accounts for each archive segment (80 earlier sessions, 17 January sessions, then February onward). Rank by the lower of the two compounded returns over that period. Require 30 trades in each scenario. If nobody qualifies or scores positively use L21. Break ties in listed order. Freeze one choice for the whole month. Replay the combined signals with a continuous account, including on wider spreads, cost stress, date omissions and quote replays. Window restarts use the same historically determined schedule.

## Evaluation

Use $1,000, modeled 1:500 leverage, up to 0.5% planned stop risk per ticket, 10 daily entries and 10 concurrent positions. Keep the 0.25R profit cushion on same-side additions and adaptive L21 brackets. Check every candidate on 231 sessions from February 2 through December 22, separately from July, at $0.32 spread, with doubled slippage and fees, and with March 18–19 omitted. Check 80 eligible 2025 sessions and 17 January sessions separately for static rules. Evaluate rolling calendar months, then replay December 4–15 and December 16–24 plus the combined quote period at six timing settings.

A research candidate must beat L21 on both full-period net and median two-month equity, stay under 10% maximum equity drawdown, take at least 100 trades including both directions, and have positive net in all other applicable candle checks. Require 20 combined immediate quote trades, both halves positive at each of four transit delays and a positive combined replay at 150 ms preflight plus 250 ms transit. WF1 also needs independent earlier validation for promotion. Passing these screens alone cannot justify live deployment. Track the $2,000 target separately.
