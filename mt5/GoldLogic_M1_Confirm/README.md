# GoldLogic M1 Confirm · trial 10

**Use Strategy Tester only. This version failed validation.** It gained 22.32R while being developed and then lost 6.02R on December M1 bars. Separate July–August provider data lost 16.01R. The terminal blocks real accounts in this EA. Demo orders default to disabled.

## How to inspect it in MT5

1. Extract the ZIP. Open **File → Open Data Folder** in MT5. Copy the included `MQL5/Experts/GoldLogic_M1_Confirm` folder into the corresponding Experts directory. Keep the three .mqh headers with the .mq5 if recompiling.
2. Refresh Navigator. Press **Ctrl+R** for Strategy Tester. Select **GoldLogic_M1_Confirm**, **M1**, a bid-based USD gold symbol and **Every tick based on real ticks**. The research used XAUUSD-STDc. The order model needs independent hedging tickets and no FIFO restriction. Netting accounts are rejected.
3. Leave `InpAllowDemoOrders=false`. No real account connection or live order permission is needed for offline replay of the supplied research. Use realistic tester spreads, commissions, delays, margin and starting capital. Examine rejected orders, the Journal and available tick history. Test new dates separately from the study. [MetaQuotes describes these settings](https://www.metatrader5.com/en/terminal/help/algotrading/testing).
4. The optional **GoldLogic_M1_Levels** indicator goes in `MQL5/Indicators`. It draws closed-candle SMA25/50/100/200 and support and resistance over the previous 60 minutes, six closed hours and previous trading day. It contains no order functions. The 30-minute breakout range is calculated inside the EA and is separate from the indicator's 60-minute lines.

## Two ways a trade qualifies

The EA checks weekdays from 09:00 to before 19:00 on the broker clock. It reads 201 completed M1 bars, 51 H1, 26 H4 and the previous D1 bar. H1 close above SMA25 above SMA50 with H4 close above SMA25 establishes an uptrend. Reverse the comparisons for a downtrend. Without agreement there is no entry.

**Quiet market, M1 ATR14 below USD 2 per ounce.** The first candle must reject SMA100 or SMA200 in the direction of the trend. The previous close must already be on that side of the average. Allow the extreme to penetrate by up to half an ATR or fall short by 0.2 ATR. Require a directional close in the final 35% of the range. Then the next completed candle must close in the same direction beyond the first candle's high for a buy or low for a sell. The higher-timeframe trend must still agree. A horizontal touch alone does not qualify.

**More volatile market, ATR14 at least USD 2, from 14:00.** Establish the 30-minute range before the two setup candles. A directional candle must break and close beyond its boundary in the direction of the higher-timeframe trend. If the next candle closes in the opposite direction back across that boundary, trade the reversal. An upward break followed by a close back below the boundary triggers a sell setup. The opposite triggers a buy setup.

Both branches use the simple mean of 14 true ranges. They wait for the confirmation candle to finish, reject confirmation ranges over 2.5 ATR, and make at most one attempt in the next minute's first ten seconds. There is no order at the earlier candle price.

## Exits and safeguards

- Stop at the wider of 1.2 ATR from the confirmation close or 0.25 ATR past the five-bar swing. Reject distances over 3 ATR, bid drift over 0.25 ATR or spreads over 12% of the entry-to-stop distance.
- Aim for up to 1.5R, stopping 0.05 ATR before the nearest opposing level from the preceding 60 minutes, six closed hours or previous day. Skip when less than 1R remains after rounding. Close the full ticket at its bracket or request an exit after 15 minutes from the entry minute or at 19:30, whichever comes first.
- Allow at most two tickets, same direction only. A second ticket needs a new setup at least three entry minutes later with the existing ticket ahead by 0.25R at the executable exit quote. No averaging down or reversal in the exit minute. Stop entering after eight entries or three losing exits per broker day for this symbol and EA.
- Default `InpRiskPercent=0.10` is the planned equity risk per ticket. The maximum input is 0.25. Two tickets approximately double the planned exposure. Orders below minimum affordable volume are skipped. Market gaps and fills can exceed planned risk.
- `InpCommissionPerLotRoundTurn` defaults to zero as a sizing reserve in account currency. Set actual fees separately in the tester. `InpDeviationPoints=10` is a request and sizing reserve. Use `InpMaxTickets=1` to compare one ticket and leave the distinct `InpMagic=2612162` unshared. Do not run multiple gold robots on the symbol during comparisons.
- The EA checks daily deal history against open tickets. Partial or uncertain orders halt new entries. Review positions and the Journal before restarting. The halt and exact expected bracket prices are in memory. On restart the EA can check inherited bracket geometry but cannot verify a manually changed original price. Timed exits need a running terminal and available quotes.

Neither the EA nor the indicator was deployed. The EA compiled successfully and its signal math was compared offline against the research. There has been no native tester run or demo execution verification for this revision.
