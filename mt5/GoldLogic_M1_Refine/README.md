# GoldLogic M1 Refine · round 19

**For Strategy Tester research. The strategy failed validation.** On a hypothetical $1,000, round 19 gained $37.89 during development and $0.46 on eight December trades. It lost $11.88 on the separate July–August history. A one-second delay turned the small tick gain into a loss. Neither the EA nor the indicator has been deployed. The EA blocks real accounts and demo orders default to off.

The release includes the source, compiled expert, an optional read-only levels indicator, the study report and an offline interactive sizing comparison. Open `sizing.html` locally in a browser. The MT5 program does not read that file or the research results.

## Inspecting the expert

1. Extract the ZIP. In MT5 open **File → Open Data Folder**. Copy the included `MQL5/Experts/GoldLogic_M1_Refine` folder into the corresponding Experts directory. Keep the three headers with the source when recompiling.
2. Refresh Navigator, open Strategy Tester with **Ctrl+R**, select **GoldLogic_M1_Refine** and choose **M1** on a bid-based XAU/USD chart. Use a non-FIFO hedging tester account. The observed symbol was XAUUSD-STDc. The EA rejects netting and delayed symbols.
3. Leave `InpAllowDemoOrders=false`. Choose **Every tick based on real ticks** and check actual coverage. Set the tester's fees, capital, margin and delays independently. Review rejected orders and the Journal. Reserve new dates for forward testing. [MetaQuotes documents the testing settings](https://www.metatrader5.com/en/terminal/help/algotrading/testing).
4. The optional `GoldLogic_M1_Levels` indicator belongs in `MQL5/Indicators`. It draws completed SMA25, SMA50, SMA100 and SMA200 plus 60-minute, six-hour and prior-day levels. The EA calculates the separate 30-minute breakout range and the M15 and M30 tests internally.

## Entry and exit rules

The broker session runs from 09:00 to before 19:00 on weekdays. The EA requires H1 close above SMA25 above SMA50 and H4 close above SMA25 for an upward trend. Reverse the comparisons for a downward trend. It evaluates only closed candles, then attempts a new entry in the first ten seconds of the next minute.

- **Quiet pullback.** When the simple mean of the last 14 M1 true ranges is below $2/oz, a candle must reject SMA100 or SMA200 in the direction of the trend. The previous close must already be on the trend side. Allow a penetration of half an ATR or a shortfall of 0.2 ATR. Require a directional close in the last 35% of the range and a subsequent directional close beyond the rejection candle's extreme. The trend must still agree.
- **Failed breakout.** At ATR14 of $2/oz or more, from 14:00, a trend candle must close beyond the prior 30-minute range. Both the last completed M15 and M30 bodies must point in the breakout direction. A second M1 candle must close in the opposite direction back through the boundary. Sell a failed upward break and buy a failed downward break. The EA builds the two intermediate candles from consecutive M1 prices on broker clock boundaries. It ignores the unfinished portions.
- **Exit.** Use the wider of 1.2 ATR and the five-bar swing plus 0.25 ATR. Skip an entry if its stop exceeds 3 ATR, bid drift exceeds 0.25 ATR, the confirmation range exceeds 2.5 ATR, or spread exceeds 12% of the quote-to-stop distance. Aim for twice that distance, capped 0.05 ATR before opposing support or resistance. Require at least one unit of reward per unit of risk. Request a time exit after 30 minutes or at 19:30, whichever comes first.

## Sizing and controls

- `InpRiskPercent=0.10` means 0.10% of the lower of balance and equity per ticket. The maximum setting is 0.25%. The simulator used a one-ounce contract, 0.01 minimum lot and 0.01 step. Live symbol specifications can differ. The expert uses [OrderCalcProfit in account currency](https://www.mql5.com/en/docs/trading/ordercalcprofit), rounds down to the available volume step, rechecks the loss at the resulting size and skips unaffordable minimums.
- `InpDeviationPoints=10` reserves ten points each way. At a point of $0.01/oz this equals $0.10/oz per fill. `InpFeeUSDPerOz=0.07` adds a round-trip reserve to the sizing calculation only. Neither setting imposes actual tester costs or guarantees a fill. Stop gaps and execution costs may exceed the budget.
- `InpMaxTickets=2` allows only same-direction additions on independent setups at least three minutes apart. The first ticket must be ahead by at least one quarter of its entry risk. This can roughly double exposure. One-ticket mode is available. No reversal in the exit minute. Stop entering after eight entries or three losing exits per broker day.
- Keep the distinct `InpMagic=2612171` unshared. Uncertain or partial outcomes halt new entries. Existing tickets need a running terminal for timed exits. Inspect the Journal before restarting. The halt and exact bracket checks live in memory. After restart only the geometry of an inherited stop and target can be checked.

The EA compiled without warnings. The historical comparisons are Python simulations with separate offline signal parity and execution mock tests. No native MT5 strategy test or demo execution was run. Broker preflight, actual fills, account conversion, fees and margin can change the results.
