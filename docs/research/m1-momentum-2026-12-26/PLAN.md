# GoldLogic M1 · Breakout and trend comparison

The benchmark is version 1.07 Trial 07, using regular Covered signals, 60 minutes and a 4R cap. A second control applies the 0.50R profit requirement to all adds, without introducing new breakout signals. Freeze the following ten trials before reviewing their profit. Keep $1,000 initial balance, 1:500 leverage, 0.50% risk per ticket, ten simultaneous positions, ten entries per day, one order per minute, three losing exits before suspending entries, and the 19:30 closing time.

| Trial | New signal | Add rule | Limit | Target cap |
|---|---|---|---:|---:|
| 01 | Only 30-minute breakouts | Covered | 60 min | 4R |
| 02 | Regular plus 30-minute breakouts | Covered | 60 min | 4R |
| 03 | As 02 with M5 and M15 confirmation | Covered | 60 min | 4R |
| 04 | Regular plus follow-through on the next M1 close | Covered | 60 min | 4R |
| 05 | Regular signals only | Covered | 90 min | 5R |
| 06 | 30-minute breakouts only as additions to regular trades | 0.50R | 60 min | 4R |
| 07 | As 06 | 1.00R | 60 min | 4R |
| 08 | As 06 with a 10-minute channel | 0.50R | 60 min | 4R |
| 09 | As 03 | 0.50R | 60 min | 4R |
| 10 | As 03 | 0.50R | 90 min | 5R |

A breakout requires the last completed minute to close at least 0.10 of its 14-bar average true range (ATR) beyond the prior channel. Its body must be at least 0.75 ATR in that direction, its close in the outer quarter and its range no more than 2.5 ATR. Direction must match the completed H1 and H4 trend used by the benchmark. Test 04 instead applies the breakout check one candle earlier and requires a directional close beyond that candle's extreme. The current candle still needs valid width. Regular entries get priority in combined tests. Support, resistance, bracket placement and stop sizing are unchanged.

Covered requires each existing same-side ticket to cover estimated remaining costs before another same-side order. The 0.50R and 1.00R rules require all existing tickets to face the proposed direction and each to show that much net open profit relative to its own planned loss. No volume escalation. Profit targets use the quoted stop distance, subject to available room before an obstacle.

Check net, drawdown, trade frequency, added tickets and their contribution. Compare fresh one- and two-month windows, including whether $2,000 was ever reached. Include the same higher-cost, earlier and later dates, tick and secondary price source checks used in version 1.07. Consider a replacement for further research only if it improves net versus the benchmark without increasing maximum drawdown, has a positive median two-month result, takes at least 100 trades with both directions, and remains profitable on each half-period, wider spread, doubled costs and both alternate feed spreads. Report all outcomes. All available dates have been used before.
