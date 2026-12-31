# Can adaptive exposure improve J18?

## Comparison fixed before fitting

This is an offline experiment on saved XAUUSD-STDc prices. Do not change the earlier models, the previously frozen forward comparison or trading settings. The profit reference is U04-P35 under the original sizing. J18-P35 retains its 4× gross position limit. JU-P35 applies J18's exit rules to U04’s original sizing as a second reference.

Compare J18 with three fixed gross limits (F48, F80, F120) and three adaptive versions (A48, A80, A120) whose maxima are 4.8×, 8× and 12× respectively. These are position values divided by the smaller of balance and equity at submission. The higher levels test the price of more exposure. Only 4.8× is designed to leave room under a 10% loss for a hypothetical 2% adverse jump. No size guarantees a maximum loss.

Use the same $1,000 starting balance, modeled 1:500 leverage, 3.5% maximum planned ticket risk and 4% combined and daily budgets. Use one ounce per lot, 0.01 increments and standard spread, slippage per fill and round-trip fee of $0.22, $0.10 and $0.07 per ounce. Stress uses $0.32, $0.20 and $0.14. On recorded quotes keep actual bid and ask at both cost levels.

## Decisions at order time

Keep the existing signal, loss tiers, expiry, initial stop, target, adaptive stop selection and rules for adding positions. Change only the gross position limit for new orders. Existing positions consume that limit. Reducing the limit can prevent an addition. It does not force a sale. Round remaining volume down and freeze it at submission.

Use four votes from closed candles. Count one each for a confirming M5 candle, a confirming M15 for buys or M30 for sells, and directional progress of at least 20% over the last 30 and 10 M1 returns respectively. Directional progress divides net change in the trade direction by total absolute change. Compare M1 ATR14 with the prior 60 true ranges and with the estimated spread plus two slippages and a fee.

1. Limit to 2× if the sizing basis is at least 4% or 6% under peak closed balance, ATR is below 1.5 times cost, ATR reaches double its reference, or no votes agree.
2. Otherwise allow the maximum if at least two or three votes agree, ATR is at least two, three or four times cost, ATR is at most 1.5 times its reference, and the last candle's true range is below 2.4 ATR.
3. Use 4× otherwise.

## Choosing a common rule

Evaluate the twelve combinations at each maximum on the 80 eligible sessions of 2025 and the 106 sessions of February–June 2026. Replay those periods continuously and in nine non-overlapping blocks of 20 sessions with the last six days included in the ninth block. For each block reset the account and test both costs. No July data, quote runs or evaluation paths are used to choose settings.

To qualify, make at least 30 trades in every full standard-cost period at each maximum, actually use elevated exposure at each maximum, retain at least 80% of J18's February–June standard profit at each maximum and keep maximum drawdown under 20% in all development accounts covering a full period. Prefer the greatest count of paired blocks profitable at both costs across all maxima. Then prefer the most pairs with higher net and lower drawdown than their fixed maximum, then the largest mean of the worst six block net results across costs and maxima, then larger total net on the continuous accounts, then lower ID. Use the top diagnostic even if none qualify. Freeze this one common setting for comparison.

## Subsequent tests and decision

Run all nine accounts on the full February–December candle history and separate July restarts, 84 overlapping 42-session July-onward windows per cost, archived bid and ask ticks with fixed and variable timing, and independent jump checks. Generate 32 paired draws using five-session blocks (327000–327031) and 16 new pairs of 21-session blocks from July onward (328000–328015). Apply the same twelve transformations to each. Reusing price movements cannot create unseen market evidence.

Check each adaptive model against ten conditions. Require eligibility, full standard profit at least as high as original U04, full standard drawdown below U04, positive July restart and positive rolling median at both costs, higher profit with no greater drawdown than the matching fixed limit over the full history at both costs, positive main and median variable quote outcomes at both costs, worst modeled 2% gap loss at most 10%, positive median in all simulated conditions at both costs in both designs and at least as many accounts profitable in both halves as J18 for each design and cost. Count the July restart and rolling median separately and combine main and variable quotes as one test. Report any failure. This research cannot justify real-money trading without fresh validation.
