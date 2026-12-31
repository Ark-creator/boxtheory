# Reversal, breakout and spike confirmation for J18

This offline experiment asks if different entry sizes make the same J18 signal set more profitable, particularly after reversals and price shocks. Keep the old strategies and saved demo checkpoint unchanged. Use the archived MT5 XAUUSD-STDc data only.

## Accounts and execution

Preserve the original J18 signals, tiered trade budget, targets, trailing decisions and one-hour expiry. The common P35 account starts with $1,000 at 1:500 modeled leverage. Maximum planned ticket risk is 3.5%, with 4% combined and daily budgets. A position multiple limits gross value including existing positions, divided by the smaller of balance and equity at submission. Freeze the order and round remaining capacity down. A signal changing the permitted size cannot force an earlier position closed.

The four prior accounts are J18 at 4×, fixed F48 at 4.8×, prior adaptive A120 and fixed F120 up to 12×. The three new accounts reduce to 2× on high risk and ordinarily use 4×. C04 never raises that limit. T48 may raise it to 4.8× and T120 may raise it to 12×. Compare with C04 to isolate the permission to go above 4×. Compare with J18 to measure the complete change.

## Signals fixed before selection

Use closed candles only. Cost is the observed or assumed spread, two adverse fill adjustments and the round-trip fee. Compare M1 ATR14 with the prior 60 true ranges. Downsize to 2× if the sizing basis has fallen at least 4% below peak closed balance, ATR14 is below 1.5 times cost, ATR14 exceeds 1.5 times the reference, or the most recent true range reaches 2.4 ATR. This decision takes priority over all signals.

For a larger order require ATR14 of at least two or three times cost, a final M1 candle body pointing in the proposed trade direction and a close at least 60% or 75% through the last three candles’ high-low range in that direction. The three candles immediately follow a 12-minute reference range. For buys, test the following patterns in order. Mirror them for sells.

1. **Spike resolution.** One of the five candles before the latest one had true range at least 2.4 times current ATR. The latest close is above the previous candle's high. This pattern is always enabled.
2. **Reversal.** The last three candles touched or crossed the earlier 12-minute low and the final close is above that low.
3. **Breakout.** The final close is above the earlier high and the last completed M5 candle is bullish.

Allow only reversals, only breakouts or both alongside spike resolution. Test the twelve combinations at each of the two maximum sizes using the same caps and budgets for both sides. For every other proposal keep the ordinary 4× ceiling.

## Ranking

Use the 80 eligible sessions of 2025 and 106 February–June 2026 sessions. Replay both continuous samples and nine separate non-overlapping periods of 20 sessions with six extra days in the last block. The candle tests assume one ounce per lot with 0.01 increments. Base costs per ounce are $0.22 spread, $0.10 adverse slippage per fill and $0.07 fee. Higher costs use $0.32, $0.20 and $0.14.

Prefer at least ten filled orders over 4× across the two standard-cost continuous samples for each maximum and no drawdown over 20% in the continuous development accounts. Rank by the number of block and ceiling pairs that beat C04 at both costs, then the number profitable at both costs, then the mean of the six worst changes in dollars against C04, then total continuous net, then lower rule ID. If none qualify, retain the first diagnostic as ineligible. Freeze one common rule before evaluation.

## Evaluation

For both cost levels report the full 231-session period, separate July restart, 84 overlapping 42-session restarts, and 15 recorded quote sessions with main timing and 64 variable delays. Keep bid and ask unchanged in quote stress, doubling the fee and slippage. Recheck 0.5%, 1% and 2% adverse jumps. Pair 32 new five-session block draws (329000–329031) and 16 new pairs of 21-session blocks from July onward (330000–330015) with each of 12 price transformations. At fixed prices compare both net change and drawdown. Replaying previously seen source prices does not establish future probabilities.

Use a separate timing check on July onward candles. Randomly move the permission to raise size among qualifying calm opportunities at the same rate as the rule on the development sample, without using future trade results. Use 100 predetermined schedules with paired sizes. This evaluates whether choosing particular trades adds value beyond taking more exposure.

Check qualification, higher full net than J18 at both costs, full drawdown no worse than J18 at both costs, positive July net above C04 at both costs, positive rolling median at both costs, positive recorded main and variable medians at both costs, no worse than 10% loss on a 2% jump, positive median in all simulated conditions, more than half of matched paths ahead of C04 in each design and cost, and beating the median randomized July net at both costs. These ten research criteria are separate from prospective validation.
