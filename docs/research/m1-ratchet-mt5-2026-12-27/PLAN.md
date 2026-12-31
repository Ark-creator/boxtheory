# Entry timing and trailing stops | Offline comparison plan

Keep the existing strategies unchanged. Test all 60 combinations on the archived XAUUSD-STDc MT5 feed with $1,000 and modeled 1:500 leverage. The original daily pause, planned 0.5%–2% tiers, 3% daily and combined entry budgets, trade limits, structural stops, targets and 60-minute maximum holding period apply. P11 clears consecutive losses between sessions. P12 carries at most one forward. Both retain their actual balances. No new trade resets a prior loss except as defined in the earlier study.

## Entry rules

All decisions are made on completed bars. Use both directions, with the existing BUY retest included in E0. Keep the original H1/H4 trend state on delayed decisions and rebuild stops and obstacles on the confirmation candle. Reject gaps and late decisions. Re-evaluate volatility and M5, M15 and M30 strength at the entry minute.

- E0 uses the unchanged P11 and P12 signals.
- E1 waits one extra candle for a directional close beyond the high or low of the signal bar.
- E2 waits up to three candles for the directional reversal from the signal body's midpoint within 0.25 original ATR. A touch of the original stop cancels it.
- E3 also requires a one-candle retest on SELL breakouts, with the high within 0.35 current ATR of the edge and a bearish close below the edge.
- E4 requires a body of at least 0.4 ATR in the trade direction and a close in the outer quarter of the candle range.

## Stop rules

R is the distance from the actual entry to the initial stop. Use the first executable quote of each later minute. Long stops use bid and short stops use ask. An existing gap, expiry or target exit takes priority. Never loosen a stop. Keep $0.20 minimum clearance and round to $0.01. A stop at modeled break-even covers modeled exit slippage and fees. A gap can still cause loss.

- T0 keeps the original stop.
- T1 moves once to cover modeled costs at 1R.
- T2 locks in steps. At 1R, 1.5R, 2R and 3R protect costs plus 0, 0.5R, 1R and 2R respectively.
- T3 uses the prior 2 ATR14 trail from 1.5R if it covers costs.
- T4 begins at 2R, following 1.5R behind the executable quote.
- T5 begins at 1.25R and follows the last three completed M1 lows or highs with a 0.15 ATR14 buffer. For shorts, convert bid highs using the current spread. Require cost coverage.

## Evaluation

Select one challenger per model using only sessions from February 2 through June 30, 2026. Exclude E0/T0 from challengers. Require at least 60 trades, over half of five-session restarts profitable, positive base and doubled-fee-and-slippage net, and equity drawdown under 20% for both. Rank by count of profitable five-session starts, then median five-session gain and stressed net. Use E0/T0 as fallback. Compare all results after freezing those choices.

Require improvement over the matching E0/T0 on July 1–December 22 profitable five-session count, median five-session gain and continuous July restart net. Require full and stressed drawdowns below 20%, more winning than losing weeks, positive base, wider spread and stressed net. Require positive immediate, combined delay, second quote check, stressed, first eight and final seven quote-session nets, with at least 20 main fills. Report all failures. Use 150 ms for the price check and 250 ms for entry transmission. A refreshed request gets 150 ms extra in the second-check stress. Test a one-minute lag in stop updates separately. Execution timings are assumed.

Count fresh $1,000 starts including flats and preserve the continuous account separately. Decompose the effect of each change against matching references. For tightened stop exits, compare with holding the same simulated ticket to its original exit. These paired trade results exclude later effects on sizing and eligibility. All dates have been reused in prior research. Selection and comparison are exploratory and cannot establish future returns.
