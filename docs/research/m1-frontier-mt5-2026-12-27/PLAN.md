# Gold M1 | Profit and drawdown test plan

Compare 14 refinements each on B02 (U) and B18 (T). Keep S06, P12, W6, B02 and B18 unchanged. Each offline XAUUSD-STDc account starts with $1,000 and modeled 1:500 leverage. Preserve the 2% maximum planned ticket risk, 3% combined and daily entry budgets, daily profit pause, protective stops and one-hour maximum holding time. A gap can exceed the planned risk. No real orders.

| Number | Single change unless stated otherwise |
|---|---|
| 01 | Limit combined gold notional at order sizing to six times the sizing basis. |
| 02 | Same, ten times. |
| 03 | Reduce risk to 75% at a 3% drawdown in closed balance and 50% at 6%. |
| 04 | Halve pullback risk if ATR14 is below eight times spread. |
| 05 | Pause for the day after two losing exits. |
| 06 | Halve risk when the last closed M30 candle opposes the entry. |
| 07 | Wait ten minutes after a losing exit before allowing another entry. |
| 08 | Raise the reward ceiling from 4R to 5R on strongly confirmed signals. |
| 09 | Raise the ordinary reward ceiling to 5R. |
| 10 | Require the last closed M30 candle to agree with a new EMA pullback. |
| 11 | Limit open tickets to two. |
| 12 | Halve risk when spread plus $0.27 is above 25% of planned entry-to-stop distance. |
| 13 | Combine 02, 03 and 09. |
| 14 | Combine 01, 04 and 08. |

R in the target rule is the pre-fill entry quote to stop distance. Existing structure and hot-candle limits keep precedence. Notional is measured at the sizing quote, with 1 lot modeled as 1 ounce. Reprice at most once under the parent policy. Never use a later fill price to resize. Drawdown for reporting includes open positions.

## Selection and checks

Choose one variant using only 80 eligible sessions from 2025 and February–June 2026. Run both samples with standard and doubled fees and slippage. Eligibility requires at least 40 trades per run, positive net and under 20% maximum equity drawdown in all four. Rank by the lowest improvement across runs versus the corresponding parent in net return minus drawdown, in percentage points, then the mean improvement, then smaller worst drawdown and code. Break an exact tie in favor of fewer active refinements. If none qualify, still evaluate the highest-ranked variant as ineligible.

Rebuild every account separately. Replay July–December and the full 231-session 2026 archive, wider spreads, doubled fees and slippage, recorded December quotes and changing delays. Report both net and drawdown for every change, including failures. Check 2026 calendar starts, 21/42 eligible sessions in 2025 and fresh 21/42-session artificial prices under two cost settings. Use 32 base draws (IDs 128–159) and eight transformations from the previous simulation. Analyze a separate instantaneous adverse gap across actual modeled holdings. Do not pool overlapping or paired observations as independent evidence.

A joint improvement means strictly more net profit and less equity drawdown than the matching parent over the same window. A candidate must show both on the 2026 full, July restart and older runs, maintain positive stressed net, produce a profitable majority of 42-session price tests and have positive December net at all three fixed check speeds and the median variable delay to qualify for further validation. These historical samples have informed prior work. No sample can establish live profitability. Any additional high-performing cases chosen after inspection will be labeled separately.
