# Short-period M1 gold study | Plan fixed before evaluating outcomes

Use only archived XAUUSD-STDc MT5 data. Preserve the earlier four forward-test setups and the original S06 baseline. No account access. Each account starts flat at $1,000 with 1:500 modeled leverage. Position sizing remains at most 2% planned per entry, with 3% combined and daily entry budgets. The ordinary S06 rules use 1% risk, or 2% with strong confirmation, falling to 0.75% after a loss and 0.50% after two. Once flat with at least 1% realized gain for the day, pause until the next broker day. All results include simulated costs. No rule raises the per-trade ceiling.

## Cases

- S06 is the prior M1 retest strategy with both BUY and SELL entries and original E0 quote refresh.
- P01–P06 replace the original entry stream. Use the H1 and H4 trend, completed M1 signal candle, ATR14, existing swing stops and structural obstacles. New signals receive the same risk tiers as S06, using closed M5, M15 and M30 candles for strong confirmation. All are mirrored for shorts.
- P01 reclaims a rolling 60-minute reference weighted by tick volume. P02 returns inside a 20-period Bollinger band. P03 breaks the range containing an inside bar. P04 retests a breakout from a compressed 12-minute range. P05 sweeps and recovers a completed H1 extreme. P06 reclaims EMA20 with M5 and M15 confirmation. Exact signal rules live in m1_pace_entries.py. Only candidate counts may guide refinement before outcome tests.
- P07 shortens the 60-minute time exit to 30 minutes. P08 caps targets at 3R, including on ordinary candles, retaining nearer structural targets. P09 uses the prior ATR trailing stop from 1.5R. R is the initial price distance to the stop.
- P10 stops new entries after the first losing exit of the day. P11 resets the loss count at the next session. P12 carries at most one prior consecutive loss into the next session. All three use the actual running balance. P07–P12 use the unchanged S06 entries.

## Selection

Use only February 2 through June 30 data for the initial choice. Derive signals again from truncated history. Require at least 60 closed trades, a majority of profitable five-session starts, positive base and doubled-fee-and-slippage net, and under 20% equity drawdown for both. Rank eligible new cases by the count of five-session finishes at or above $1,025, then profitable count, median net, then stressed net. Keep S06 as fallback. The extra $25 is a common measuring point for speed, not a return forecast or new trading target.

Evaluate every complete five-, ten- and twenty-session restart. Each start resets the account to $1,000 and preserves indicator history. Include flat periods in denominators. Keep early and later starts separate, excluding crossing windows from both splits. Also compare five-session blocks on the continuous account, with no account resets. Evaluate the later split beginning July 1 only after freezing the early selection. These dates have been studied in the past. All findings are exploratory.

## Decision rule

To improve on S06 require strictly more profitable five-session starts, a higher five-session median net and more five-session finishes at or above $1,025 from July onward. Also require a higher July restart net, a positive majority of later 10- and 20-session starts, more positive than negative weeks, positive full, wide-spread, higher-cost and March 18–19 omission results, and full and stressed equity drawdown below 20%.

Test observed bid and ask quotes from December 4–24 with 150 ms for a check and 250 ms transmission. Require at least 20 main fills, positive immediate, combined, recheck and doubled-fee-and-slippage nets, and both separate 8- and 7-session restarts profitable under the combined timing. Also check 16 fixed timing combinations. These settings are assumptions. Keep the original forward roster unchanged regardless of the results.
