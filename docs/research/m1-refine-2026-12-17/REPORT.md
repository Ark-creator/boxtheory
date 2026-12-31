# Gold M1 scalping • rounds 11–20

**Round 19 improved the broker backtest but failed validation. Keep it in the tester.** The July–August check lost $11.88 on a simulated $1,000. On the December ticks, delaying entry by one second changed a $0.52 gain into a $1.18 loss. Only five trades filled at the first quote. No real or demo orders were placed.

[Compare lot sizes and risk interactively](sizing.html) · [Study plan](PLAN.md) · [All rounds](selection.json) · [Validation and sizing data](validation.json)

## Results at equal risk

Each row starts separately with $1,000 and targets 0.10% of the smaller of equity and balance per ticket. Returns include estimated costs. Drawdown measures the largest drop from a previous equity high, including open positions. The M1 estimate uses a conservative order of intraminute prices. Dates use the broker calendar in 2026.

| Sample | Round 10 return | Round 19 return | Round 19 drawdown | Wins / trades | Stress return, round 19 |
|---|---:|---:|---:|---:|---:|
| Sep 7–Nov 30, development | +2.112% | +3.789% | 0.471% | 49 / 89 | +2.957% |
| Dec 1–15, M1 | −0.556% | +0.046% | 0.270% | 4 / 8 | +0.002% |
| Dec 4–15, bid/ask ticks | −0.291% | +0.052% | 0.274% | 3 / 5 | +0.021% |
| Jul–Aug, separate feed | −1.476% | −1.188% | 1.635% | 8 / 31 | −1.286% |
| Dec 16, new day | −0.051% | 0.000% | 0.000% | 0 / 0 | 0.000% |
| Sep 7–Dec 16, broker M1 including development | +1.490% | +3.832% | 0.471% | 53 / 97 | +2.954% |

**Activity.** Over the full broker history, 97 tickets on 73 trading days averaged **1.33 trades per day**, or 2.49 on the 39 days with a trade. There were 65 buys and 32 sells. Only one entry added to an open position. Restricting the system to one ticket reduced the full return to 3.739% and reduced the separate-feed loss to 1.091%. The evidence for scaling in is weak.

**Where the profit came from.** Development supplied $37.89 of the $38.32 full-period gain. November alone supplied $20.60. Removing the strongest development day from the recorded daily totals leaves $33.10. In contrast, removing the best December day leaves a $0.28 loss. The full path carries its balance into December, so its lot rounding differs slightly from the separate $1,000 December run. Full-period closed balance drawdown was 0.398%, below the 0.471% open-equity estimate.

**What failed.** Both December checks fell below the planned ten-trade minimum. The two active tick dates are part of the December M1 sample. On December M1, doubling slippage and fees left just $0.0199. Unit-risk results were slightly negative at −0.103R in that case. Actual lot rounding and the different stop distances explain the change in sign. One R here is the distance from simulated fill to stop, before exit costs.

For Dec 4–15, the M1 proxy gained $0.56 versus $0.52 on actual bid/ask quotes. All five tick trades were buys. With 1 or 5 seconds of entry delay the results were −$1.18 for three trades and −$0.19 for four. Four signals failed the price drift check under each delay. This test models waiting for an entry quote. It omits server processing and exit delays.

July–August lost $1.32 on 10 quiet pullbacks and $10.56 on 21 reversals. Both months lost money. This feed also rejected 82 of 175 signals for price drift. Different dates, prices, spread and session alignment prevent attributing the loss to one cause. The planned 2% drawdown screen passed at reference risk, but the trade count and profitability screens failed. The sole new date since the previous study produced no setup. These historical checks were previously inspected, so there is no evidence of sustained forward profitability.

## How each round informed the next

All rounds used the same development dates and size rule. A reversal trades against a failed breakout. For example, a failed upward break can trigger a sell. Agreeing with the failed move means the last completed intermediate candle closed **up** in that example.

| Round | Change and observation | Trades | Net return | Equity drawdown | Stress return | Score |
|---|---|---:|---:|---:|---:|---:|
| 10 | Prior control. Stress turned October negative. | 116 | 2.112% | 0.728% | 1.226% | 1.38 |
| 11 | Require M5 to agree with every trade. Drawdown fell but many profitable pullbacks disappeared. | 35 | 0.866% | 0.424% | 0.565% | 1.33 |
| 12 | Keep M5 only for reversals. Restoring the quiet setup recovered $6.77 of pullback profit. | 47 | 1.549% | 0.466% | 1.091% | 2.34 |
| 13 | Substitute M15 for M5. More reversals filled, but those trades lost $1.64. | 56 | 0.999% | 0.765% | 0.534% | 0.61 |
| 14 | Substitute M30. Reversal losses grew to $6.02. This suggested testing the direction of the move that failed. | 58 | 0.559% | 0.951% | 0.094% | 0.09 |
| 15 | M30 must agree with the breakout before fading it. Reversals gained $15.98. | 103 | 2.872% | 0.597% | 1.992% | 2.91 |
| 16 | Require M15 and M30 to agree with that breakout. Fewer trades, stronger stress result and smaller drawdown. | 89 | 2.898% | 0.547% | 2.095% | 3.83 |
| 17 | Also require M5 agreement. Eight trades disappeared with little further drawdown benefit. | 81 | 2.391% | 0.546% | 1.664% | 3.05 |
| 18 | Restore round 16 entries. Raise the target cap from 1.5 to 2 times initial risk. Profit rose but 29 positions timed out. | 88 | 3.312% | 0.546% | 2.506% | 4.59 |
| **19** | **Allow 30 minutes instead of 15. Only seven timed out. Return rose and drawdown fell.** | **89** | **3.789%** | **0.471%** | **2.957%** | **6.26** |
| 20 | Raise the cap to 2.5 times risk. Target exits fell from 43 to 33, profit fell and drawdown rose. | 87 | 3.132% | 0.664% | 2.347% | 3.53 |

The score divides the lower of the base and stressed returns by the higher equity drawdown, with a 0.10 percentage point denominator floor. All eleven candidates met the development activity screen. The study froze the highest score before replaying the comparison periods. Changing exit timing can change subsequent eligibility, hence the different trade counts even with identical entry signals.

## What changing lot size did

The comparison below keeps initial capital at $1,000. The full period includes the optimization window. The earlier feed illustrates the downside of increasing risk.

| Risk per ticket | Full broker lots, min / median / max | Full net | Full drawdown | July–August net | July–August drawdown |
|---|---:|---:|---:|---:|---:|
| 0.05% | 0.02 / 0.12 / 0.23 | +$18.96 | 0.231% | −$5.63 | 0.787% |
| 0.10% | 0.05 / 0.24 / 0.47 | +$38.32 | 0.471% | −$11.88 | 1.635% |
| 0.20% | 0.12 / 0.50 / 0.99 | +$78.06 | 0.951% | −$24.05 | 3.305% |

The observed XAUUSD-STDc contract has **1 ounce per lot**, minimum 0.01, step 0.01 and maximum 1,000 lots. These lot numbers apply only to this contract. A median is a descriptive statistic. Never copy it to a different symbol. [MetaQuotes defines the contract and volume fields](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants).

At $1,000 the initial 0.10% budget is $1.00. A $3.20 quote-to-stop distance plus $0.27 for fills and fees gives $3.47 per lot. Rounding down gives 0.28 lots and $0.9716 planned risk. A stop gap can lose more. Two tickets can roughly double the planned exposure. With $100 at 0.05%, 25 entry attempts fell below the minimum size and 73 tickets closed. Skipped trades change which later signals can fill. No margin, currency conversion, minimum cash charge, financing or liquidation model was applied. The $100, $1,000 and $10,000 scenarios are hypothetical USD equivalents.

## Replay details and verification

- M1 supplies both entry candles. Quiet entries at ATR14 below $2/oz require a trend pullback to SMA100 or SMA200 and a subsequent close through the rejection candle's extreme. Faster markets from 14:00 require a failed 30-minute range break, M15 and M30 in the direction of the break, and an M1 close back through the boundary. M5 was tested and omitted. H1 uses SMA25 and SMA50, H4 uses SMA25, and the previous D1, six closed hours and preceding 60 minutes provide opposing levels.
- The backtest rebuilt intermediate candles from completed M1 bars on broker boundaries. Weekday entries run 09:00 to before 19:00. Stops use the wider of 1.2 ATR and the five-minute swing plus 0.25 ATR. Targets are capped at twice the initial distance and shortened before opposing levels. Skip if potential reward is less than the initial risk. Exit at the bracket, 30 minutes or 19:30. Two same-direction tickets require distinct signals, three minutes apart, with the first already ahead by at least 0.25 of its initial risk. Daily limits are eight entries and three losing exits.
- M1 uses a $0.22/oz spread proxy, adverse $0.10/oz per fill and a $0.07/oz round-trip fee. Stress doubles slippage and fees, reserving both in size. Ticks use observed bid and ask. Stops take precedence on M1 ties. Opening gaps can exceed the stop. M1 drawdown allows favorable then adverse extremes within the brackets, which can overstate the decline if a position already exited. Tick marks follow observed order. Neither model bounds future drawdown.
- The earlier sample uses Twelve Data XAU/USD and a UTC+3 calendar proxy, with $0.37 assumed spread. The broker replay uses 100,152 M1 bars including Dec 16, plus higher-timeframe warmup. The overlapping tick period uses 3,710,032 quotes. Input hashes and reconciliation counts are in the validation file.
- These are Python replays. The MT5 expert compiled with zero errors or warnings. An offline translation of its signal logic matched 70,200 decisions, including holds. Mock execution checks covered sizing, limits and account restrictions. No native Strategy Tester or demo execution run was performed. MetaQuotes explains [forward periods and execution delay](https://www.metatrader5.com/en/terminal/help/algotrading/testing).
- Reproduce from the repository with its private archives and the project Python environment. Run `python -B scripts/research/m1_refine.py --validate --fixtures` to verify the frozen choice and regenerate comparisons, then `node scripts/research/render_m1_refine.cjs`. The separate `--freeze` action refuses a different existing selection. The ZIP does not contain market data or account settings.
