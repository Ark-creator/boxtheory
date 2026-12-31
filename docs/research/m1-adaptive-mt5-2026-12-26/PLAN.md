# Gold M1 · Ten experiments on both strategy families

This plan is fixed before replay. The same archived MT5 XAUUSD-STDc history informed the ideas. The results will remain exploratory even with chronological splits. No live trading.

Compare both L21 and WF1 against their respective original 2% risk controls. WF1 retains its original schedule picked using prior 60-session returns. R10 is the primary combined test. All money amounts are USD equivalents, with $1,000 initially, modeled 1:500 leverage and 0.01 lot increments. Continue to require a fresh signal for each same-side addition, at least 0.25R of profit on every existing ticket, a maximum of ten tickets and ten entries per day and no more entries after three losing exits that day.

| Test | Change relative to control |
|---|---|
| R01 | Require an additional bullish closed M30 bar for BUY breakouts. |
| R02 | Replace BUY breakouts with the next completed bullish M1 retest. Require its low within 0.35 ATR of the original resistance, a close back above resistance, and continued H1 and H4 agreement. Keep unrelated signals. |
| R03 | Plan 1% normally or 2% on strong signals. Strong requires H1, H4, M5, M15 and M30 direction agreement plus the last completed M1 body in the trade direction of at least half an ATR. |
| R04 | R03 with 0.75% after one consecutive losing exit and 0.50% after two or more. A profitable exit resets the streak. Carry consecutive losses across sessions. |
| R05 | R04 with a 3% combined open risk cap and a 3% daily loss budget. Reject a ticket if its full size will not fit. |
| R06 | Allow one bounded quote refresh at dispatch after the simulated price check, while flat only. |
| R07 | Trail after 1.5R of favorable movement, 2 times the latest completed M1 ATR14 behind the first price of each minute. Tighten only and require at least estimated exit costs covered. |
| R08 | R05 sizing and limits, R06 execution and R07 trail. |
| R09 | R08 with the R01 confirmation. |
| R10 | R08 with the R02 retest. |

For R05 and R08–R10, reserve the higher of each original planned loss and its actual fill to initial stop loss with exit costs. Do not recycle protected gains from a trailing stop. Cap aggregate risk at 3% of the lower of balance and marked equity. Project all those losses from current balance against 97% of the broker-day opening balance. These are admission rules. Delays or gaps can still cause larger losses.

For R06 and R08–R10, if either side of the quote changes, allow the latest bid and ask known at the check only when both moves are within the smaller of $0.10 per ounce and 5% of signal ATR. Recompute the full trade on that quote, including bracket, size and margin. Reject a stale or invalid setup, keep the original 10-second entry window, and freeze the new request in transit. This models immediate local recalculation and no extra server round trip. Separately test a second 150 ms check before sending any refreshed order. No relaxed price checks for additions.

## Evaluation

Run February 2–December 22, 2026, a July–December restart, a wider $0.32 spread, doubled slippage and fees, and a run skipping March 18–19. The base spread is $0.22, with $0.10 per fill in slippage and a $0.07 round-trip fee per ounce. Report profits by broker week including zero-trade weeks and the final partial week. Test L21 separately on 80 earlier 2025 sessions and 17 January 2026 sessions. WF1 uses those earlier dates for training.

Use only February–June for a preliminary selection by median weekly return, then net profit, in each family. Require at least 60 trades, positive profit and equity drawdown below 20% in that part. Hold the choice fixed for the July restart. A full research pass requires positive base, wider, doubled-cost, omission and July results, maximum base and doubled-cost drawdowns below 20%, more winning weeks than losing weeks, and at least as many winning weeks as the original control. Require positive results on recorded quotes with immediate execution, a 250 ms transmission, a 150 ms check, both together and the additional check. Require at least 20 completed trades under the combined timing, and positive results in each separately restarted quote period. If no variant passes, report that outcome.

The 15 quote sessions from December 4–24 overlap the longer candle history. Only a later, unused and verified broker archive can support fresh-data validation. No alternative price feed or synthetic future prices.
