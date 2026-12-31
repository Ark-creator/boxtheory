# GoldLogic M1 · MT5 broker history only

The benchmark is version 1.07 Trial 07, using regular Covered signals, 60 minutes and a 4R cap. A second control applies the 0.50R profit requirement to all adds, without introducing new breakout signals. Repeat the ten previously defined trials on the same broker archive. Keep $1,000 initial balance, 1:500 leverage, 0.50% risk per ticket, ten simultaneous positions, ten entries per day, one order per minute, three losing exits before suspending entries, and the 19:30 closing time.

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

Use only XAUUSD-STDc data from the broker’s MT5 history. Keep broker calendar labels. Compare full-period returns, drawdowns, additions, and fresh one- and two-month starts on MT5 bars. Test modeled costs separately. Compare the December 4–15 minute bars against recorded bid and ask ticks on those same eight sessions, then delay the entry decision by one, two or five seconds. These timing comparisons are descriptive because the sample is small.

A candidate must improve full-history net over Trial 07 without increasing maximum equity drawdown, have a positive median two-month return, make at least 100 trades across both directions, and remain profitable in February–June and July–December 22 separately, with the wider spread and with doubled fees and slippage. These are the existing broker criteria. The histories were used before.
