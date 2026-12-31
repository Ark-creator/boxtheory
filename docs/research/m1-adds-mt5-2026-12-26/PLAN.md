# GoldLogic M1 · Restrictions on additions to winners

Use only archived XAUUSD-STDc prices from the MT5 broker. This is a retrospective sensitivity study. Keep L21 as the reference. **A01 is the primary comparison** because a maximum of two tickets limits the sum of planned entry risks to approximately 1% at stable equity. The other nine restrictions are exploratory. Publish all variants. No live account or demo orders.

Use the same regular and confirmed breakout signals, 09:00–18:59 broker time, 60-minute hold, flat by 19:30. Adaptive stops and targets from E06 apply to every case. Each new entry requires a signal and no exit in the same decision minute. All active tickets must face the proposed direction and individually clear the specified profit threshold after estimated exit costs. R is that ticket's initial fill-to-stop distance plus the exit cost reserve, per ounce. Preserve ten entries a day, stop entering after three losing exits and allow at most ten simultaneous positions. Start at $1,000 with 1:500 modeled leverage, sizing to at most 0.50% planned risk per ticket on the lower of balance and equity. The realized loss may cross this budget.

| ID | Rule |
|---|---|
| L21 | Add when each ticket reaches 0.25R net. |
| E06 | Require 0.50R. |
| L19 | No additions. |
| L20 | Require 1R. |
| A01 | L21, cap at two simultaneous tickets. |
| A02 | L21, cap at three. |
| A03 | L21, cap at four. |
| A04 | L21, wait at least three entry minutes from the latest opening to add. |
| A05 | L21, wait five entry minutes. |
| A06 | Raise the threshold by 0.25R for each active ticket, starting at 0.25R and capped at 1R. |
| A07 | L21 for the second ticket. Require 1R on each open ticket for all further additions. |
| A08 | L21, allow only regular signals to add. |
| A09 | L21, allow only confirmed breakout signals to add. |
| A10 | L21, cap at two and wait five entry minutes for additions. |

The number of tickets changes neither the 10-entry daily limit nor the original per-ticket budget. A fresh entry from flat uses the same rules in every case. No ticket is added to a losing position.

## Evaluation

Recheck 231 sessions from February 2–December 22, 2026 on candles with 0.22 base spread, a 0.32 spread separately and separately double the 0.10 slippage per market fill and 0.07 fee per ounce round trip. Repeat the earlier March 18–19 exclusion with full resizing, preserving the candles. Include 80 usable sessions in 2025 and 17 sessions from January 8–30, 2026 as separate checks. Compare fresh one- and two-month starts. These data have been used before. Overlapping windows are descriptive.

Replay all 15 recorded sessions and the December 4–15 and December 16–24 splits independently. In the first-quote runs, freeze lot size, direction, stop and target at the original decision. Compare unchanged immediate execution with 250, 500 and 1,000 ms order transport delays. Use the latest recorded quote at or before arrival. Market fills include adverse slippage. Repeat with a 150 ms check before sending and 250 ms after sending, and with a 250 ms check only. Preflight rejects a changed bid or ask, a price too old or dispatch outside the first ten seconds. Reject protective prices outside permitted geometry at arrival. Existing positions can close in transit. Never reevaluate the signal or recalculate the order size after sending. Exits remain at the modeled stop, target or time rules. No partial fills, queue, disconnects, native order checks or actual broker executions are observed. These assumptions are distinct from the earlier tests of choosing the entry quote later.

A restriction needs positive base, wide, stress, March-exclusion, January and 2025 results, maximum base drawdown below 10%, a positive median two-month return, and better base drawdown and lower peak initial stop exposure than L21. It must be profitable on each quote split at 0, 250, 500 and 1,000 ms of transport and in the combined 150 ms preflight plus 250 ms transport check. A pass would still require prospective demo validation. Measure any doubling separately.
