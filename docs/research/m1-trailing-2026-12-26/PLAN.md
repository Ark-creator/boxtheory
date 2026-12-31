# Round 19 trailing stops and gradual frequency increases

Use the existing offline broker study for February 2 through December 22, 2026. Keep the restored MT5 tester unchanged. The historical prices have already been studied. An initial reproduction of the immediate trailing comparison was available before writing this design. The delayed start is an exploratory check for premature exits.

## Isolate the exit

1. Reproduce the original 314 tickets. For a paired M1 diagnostic, freeze every opening time, direction, entry fill, volume, initial stop and profit target. Only exits can change. Require an unchanged replay to reconstruct the whole original ledger. This comparison ignores whether the changed equity and loss history would allow those same future trades.
2. Separately replay the original signal stream with all account controls active. Let earlier exits affect subsequent entries and sizing.
3. Use the original fixed exit as control. Compare it with the prior rule that tightens the stop toward half the open net profit at the first quote of each later minute when legal. Also test one delayed version that requires open net profit at least equal to the initial planned loss including exit slippage and fees. The delayed version uses the same ratchet. Stops never loosen. Handle stops, targets and expiry at the opening quote before moving a stop.

## Increase opportunities in steps

For each exit rule, add the existing failed 15-minute breakout setups with ATR14 at least $6, $5, $4 and $3 per ounce, cumulatively admitting more signals as the threshold falls. These thresholds were informed by signal counts. Use the two closed M1 candles and aligned M15 and M30 context in the existing Local 15 rule. Give Round 19 priority on simultaneous signals. Recalculate the account for every configuration.

Use $1,000 USD equivalent, 1:500 leverage, one ounce per lot, 0.10% sizing, the original structural stop, cap at 2R or the next obstacle and 30-minute expiry. Keep session, spread, spacing, two-ticket, no-averaging-down, eight-entry and three-losing-exit safeguards. No 60% stop cap or lot multiplier.

## Checks

Report net after costs, frequency across all sessions and peak-to-trough equity drawdown. Compare with the original under a wider spread, doubled slippage and fees, earlier and later broker periods, recorded quotes including a one-second entry delay, and the earlier independent price feed. These are overlapping sensitivity checks. Do not add their returns.

Screen for a higher full-period net than the original with no higher drawdown, positive results under both cost stresses and in each subperiod, and positive recorded-quote, delayed-quote and alternate-feed results. Always show failures and sample sizes. No automatic adoption, deployment or orders.
