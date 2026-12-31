# Second round | Can exits improve the 6× versions?

This is exploratory. Historical results, including the quote losses, were already known when these tests were designed. The starting points U01 and T01 reduced gap sensitivity. They also traded more frequently and earned less in the full 2026 replay. All six alternatives keep the same exposure ceiling, trading hours, cost model, signals and initial protection.

| Test | Change from U01 or T01 |
|---|---|
| A | End entries for the day after a flat balance gain of 0.50%, down from 1%. |
| B | Same, at 0.75%. |
| C | After price moves 1R in favor, move the stop to cover modeled exit slippage and fees. |
| D | Same, at 1.5R. |
| E | Same, at 2R. |
| F | After 1.5R, trail by twice ATR14 as long as the proposed stop covers costs. |

Use the executable side of the first quote of each later minute. R here is the distance from the filled entry to the original stop. Never move a stop away from profit. Keep the order active if the proposed stop has too little clearance. Gaps can still produce losses.

Freeze one choice by the same eligibility and worst paired improvement test as in [the first plan](PLAN.md), measured against U01 or T01 over the four development runs. Break ties by mean improvement, lower worst drawdown and code. Report even a failed screen. Evaluate all on the 2026 archive, July restart, combined cost stress and three quote speeds. Compare the selection and its unchanged capped parent over the same 64 delay schedules. Also compare on 32 further paired base price draws, IDs 160–191, under the same eight transformations and two cost settings for 42 sessions. Check net, drawdown and the $4,000 target. This follow-up cannot change the first selection or qualify an account for live trading.
