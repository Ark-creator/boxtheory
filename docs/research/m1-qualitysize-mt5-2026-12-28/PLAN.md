# Adaptive gold sizing study

## Rules fixed before testing

Run three entry families on saved XAUUSD-STDc only. G15D4 is the reference strategy, E02 avoids the unfavorable half of a choppy range and E03 requires confirmation on a rapid reversal. Keep each family's original proposals, vetoes, direction, stop loss, take profit, duration, trailing, concurrency and lot rounding rules. Both directions use the same quality test. Never change a submitted order's size using later prices.

Each family has four versions. A suffix indicates a change to sizing. The unsuffixed version uses the existing G15D4 sizing protections. A common factor scales both the planned risk budget and gross ceiling, with open quantity deducted from the resulting gross capacity. The usual separate pullback and prior-loss adjustments remain. Maximum planned risk is 3.5% per ticket, 4% combined and 4% daily. Maximum order-time gross position value is 4× the smaller of equity and balance. Model $1,000 starting capital and 1:500 leverage on every restart.

The original factor B is 0.5 raised to the number of conditions present out of three. They are weak confirmation (M5 and M15 must both agree for buys, M5 and M30 for sells), elevated or low movement (ATR ratio above 1.5 or ATR below three times cost), and account drawdown (the smaller of equity and balance is at or below 96% of peak closed balance). Cost is current spread plus twice slippage and the round-trip fee.

Calculate a score of zero through four from completed candles. Add one each for a favorable M1 body, 10-minute efficiency in the proposed direction of at least 0.20, a favorable M15 candle and a favorable M30 candle. Efficiency is net price change divided by the sum of absolute changes. Treat a setup as adverse if any of the following apply.

- Signed 60-minute efficiency in the proposed direction is at most −0.20.
- The most recent true range is at least 2.4 times M1 ATR14.
- The 30-minute path has at least ten sign changes and absolute efficiency at most 0.20.
- The original elevated or low movement condition applies.

| Suffix | Sizing factor |
|---|---|
| None | B |
| U | 0.75 × B on every order. This tests the effect of a broad reduction. |
| Q | 0.5 × B for an adverse setup or score at most one. Otherwise 0.75 × B for score two and B for score three or four. |
| R | Same as Q, except use 0.75 in place of 0.5 when the original weak confirmation is the only original cut, the setup is favorable and the score is at least three. |

R can restore part of a size reduction up to 3× gross in that case. It cannot override an account or volatility cut. No setting increases the original maximum limits. Compare Q and R with U to separate selectivity from a blanket reduction. Compare R against Q to isolate the partial restoration. Recalculate account state after each fill, including changes in later order eligibility. Report any differences on identical trade lists separately.

## Evaluation

Use the prior candle assumptions of $0.22 spread, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Higher-cost runs use $0.32, $0.20 and $0.14 respectively. Use recorded spreads with both fee and slippage levels for quotes.

Replay 80 sessions of 2025, 106 sessions through June 2026, all 231 sessions from February through December 2026, a 125-session July restart and 84 overlapping 42-session restarts. Use 15 recorded sessions with one fixed and 64 variable execution schedules, plus separate jump losses up to a 2% price move.

Run a new sample of 32 five-session block sequences and 16 pairs of nonoverlapping 21-session blocks from July onward, each under 12 conditions. Share each 42-session price path across all versions at both costs. Repeat all tests of simulated prices on the preceding entry study's 576 primary paths as a separate stability check. Keep the two batches separate when scoring. Simulations reuse the archive and cannot establish future probabilities.

Apply the same eight criteria as in the entry study, relative to each version's own unsuffixed parent. Require higher full net at both costs, full drawdown at most 10% at both costs, positive July net above the parent at both costs, positive rolling median at both costs, positive fixed and variable-median quote net at both costs, at most 10% immediate loss on a 2% adverse jump, positive median in all twelve simulated conditions in both designs at both costs, and more paths profitable at both costs than the parent in each design of the new batch. Require all eight for promotion. Also report profits in both halves, both batches and comparisons with the uniform cut. Keep the settings fixed, the existing demo comparison unchanged and all work offline.
