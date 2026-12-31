# GoldLogic M1 Swing study plan

Fixed on 16 December 2026 before calculating M1 Swing returns. The archive and V2 results have been inspected. This comparison is retrospective, including the later checks. Use raw MT5 calendar labels for the broker symbol XAUUSD-STDc. All price rules use USD per ounce.

## Signals

Evaluate once at each M1 close on weekdays from 09:00 through 18:59 broker time. Require 200 consecutive completed M1 bars, the latest completed 50 H1 bars and 25 H4 bars, and the previous trading day. Use arithmetic means. Buy only when the last H1 close exceeds its 25 SMA, the latter exceeds the 50 SMA and H4 closed above its 25 SMA. Mirror for sells.

Look for a directional M1 candle closing in the final 35% of its range toward the trend. Skip zero ranges and ranges above 2.5 times mean true range over 14 M1 bars. A bounce requires the previous close on the trend side of a level, a wick or body extreme from 0.50 ATR beyond to 0.20 ATR short of it, and a close back on the trend side. Check current M1 SMA200, 100, 50 and 25, then support or resistance from the preceding 60 M1 bars, six completed H1 bars and previous D1. Never use a forming higher candle.

## Execution

Require a bid within 0.25 ATR of the signal close and a spread at most 12% of the quote-to-stop distance. Use the wider of 1.2 ATR from the signal close or the five-bar swing plus 0.25 ATR. Reject risk above 3 ATR. Round stops outward and targets inward. Limit the target to 0.05 ATR before the nearest opposing horizontal level still ahead of the close. Require at least 1R of available reward after rounding. Skip invalid broker brackets. One attempt in the first ten seconds of a new minute.

Allow two independent trades in the same direction. Each needs its own qualifying candle. Separate entry minutes by at least three minutes. Require the first position to be ahead by 0.25 of its initial stop distance on the executable exit side before adding. No averaging down, simultaneous opposing positions or immediate reversal. Close on SL, TP, a time limit measured from the entry minute or the first available quote at or after 19:30. Stop adding after eight entries or three losing exits per broker day. Sizing for demo defaults to 0.10% of equity per leg with no increase after losses. The research uses unit risk per leg, without account sizing.

## Optimization and checks

Run eight combinations on September 7 through October 30. Compare all levels against a slower filter (only SMA100, SMA200 or horizontal rejection), 1.5R versus 2R desired targets, and 15 versus 30 minutes. For each run the same rules with the second ticket disabled. Rank two-ticket settings by the smaller of September and October mean daily net R under base costs. Break ties by lower drawdown, then fixed enumeration order. Require at least 30 closed trades in development. Keep the top-ranked configuration for the later comparison even if negative. No additional tuning on later results.

Check November 2 through December 3 separately. Then check December 4–15 from flat using observed bid/ask ticks and corresponding minute bars. M1 uses a fixed 0.22 spread from the preceding study, adverse opening gaps, capped targets and stop-first ties. On M1 apply opening exits and time limits, consider a new signal, then apply intraminute extremes. Ticks use observed quote order. Base costs assume 0.10 adverse slippage per fill and 0.07 round-trip fees. Stress doubles both, leaving spreads unchanged. Also report spread alone. Compare 1- and 5-second tick delays. Never sum overlapping studies.

Require positive base and stressed results in development, later M1 and later ticks, and an improvement from the second ticket in later data before describing this as a promising multi-entry system. Check both directions and drawdown. Even a pass would require new broker history, native testing and independent demo validation. No real trading or deployment.
