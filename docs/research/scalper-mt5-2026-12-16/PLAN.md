# GoldLogic RSI V2 broker replay plan

Written on 16 December 2026 before computing these broker replay returns. Earlier research through October and the local MT5 symbol and clock probe are known. This is retrospective research. No live orders, changes to terminal settings or deployment.

Use the visible broker USD gold feed, XAUUSD-STDc. The current tick and M5 labels appear two hours ahead of UTC. Treat UTC+2 as a working assumption for 3 November through 15 December 2026 inclusive, after the earlier model freeze and both autumn clock transitions. Use 2 November for warmup and start flat. Use full available trading days, flag missing history, and show November and December outcomes separately. Check sensitivity to a one-hour shift either way. Do not select the clock by performance.

Compare these fixed rules using identical data and independent one-position replays.

1. **Reference** uses the native EA's V2 M5 signals and initial stop or full 1.5R target, with no time limit.
2. **Time exit** keeps the bracket but liquidates at the first quote at or after 60 minutes from entry if still open. This is the main experiment proposed in the [previous protocol](../scalper-upgrade-2026-11-02/PRE_REGISTERED.md). Measure time in market and overnight exposure as well as return.
3. **Entry limits** keeps the original exits. Reject a spread above 5% of planned stop distance on either side, more than three entries per UTC day, or a new entry within 30 minutes of the previous exit. The latter two mirror the project's demo controller in isolation. This tests whether limiting repeated entries and quote costs reduces drawdown.

Use MT5 bid-based M5 closes, 203 active bars and the actual PHP V2 signal calculation. Prefer observed bid and ask ticks, first eligible quote at the close, three-minute expiry, 0.1R quote drift, conservative tick grid rounding and observed stop gaps. If tick history proves incomplete, explicitly label any lower-resolution fallback and its assumptions. Count skipped signals and report positions open at the cutoff separately. Never use a future quote to decide entry, assume overlapping positions or retrospectively delete trades.

Primary costs are the observed spread plus the earlier study's assumed USD 0.10/oz adverse slippage per fill and 0.07/oz round-trip fee. Stress by doubling slippage and fees. Show observed spread alone as a diagnostic. No claim about actual account charges, lot size, available margin, broker acceptance, carry or execution latency. R is filled entry-to-stop distance before fees. Report results including trade count, net R, win rate, profit factor, peak-to-trough closed drawdown and exposure. Check sensitivity to delayed entry.

For a variant to merit further testing as an improvement, require positive stressed and base totals, better base net R than the reference, no increase in base drawdown, and positive base results in both exit months. A losing reference stays experimental even if a variant loses less. No more tuning on these returns. Even a pass needs new independent data and demo execution checks.

## Coverage decision before computing returns

The terminal returned bid/ask ticks for only eight broker trading dates, 4–15 December. Check them against M1 OHLC and replay this subset from flat through the last available tick. Run an independent M1 fallback on the full sample, including a separate M1 run at the same dates as the ticks for comparison. Never add those returns together. Fix the M1 ask markup at USD 0.22/oz (observed tick median), with 0.29 as an extra sensitivity (observed maximum). These are assumptions for the entire period. Using each minute's eventual minimum spread at its open could introduce lookahead. For M1, process opening gaps first, then a due time exit at the open, then intraminute extremes with stop first in ties. Entries use the open, before intraminute exits. Use delays of 60 and 120 seconds for M1, plus 1 and 5 seconds on ticks. These are hypothetical single attempts.
