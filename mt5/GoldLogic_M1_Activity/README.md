# GoldLogic M1 Activity · Strategy Tester only

This experiment compares two ways of getting more trades with the original round 19 strategy. Both raised frequency and reduced net profit on the full broker sample. All three lost money on the separate July–August feed. This expert rejects both demo and real accounts outside Strategy Tester. It does not replace the previous expert.

## Compare the three modes

1. Extract the archive. In MT5 use **File → Open Data Folder**. Copy the included `MQL5/Experts/GoldLogic_M1_Activity` folder into the matching Experts directory. Keep the four headers together with the source when recompiling.
2. Refresh Navigator. In **Strategy Tester** choose **GoldLogic_M1_Activity**, M1, a bid-based USD gold symbol, a non-FIFO hedging account and **Every tick based on real ticks**. Check which dates have actual quotes. The study used XAUUSD-STDc with 1 ounce per lot and 0.01 lot steps.
3. Compare the three values of `InpModel` using identical dates, balance, margin, fees, spread and delays. Check the tester report and Journal for missing data and order rejections. Use new dates separately. See the [MetaQuotes tester guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing).

| InpModel | Entry rules |
|---|---|
| Baseline19 | Default. Use H1 and H4 trend for quiet SMA100/200 pullbacks or volatile afternoon reversals. Reversals require M15 and M30 agreement with the failed breakout. |
| RejectM5 | Keep round 19. In high volatility with H1 and H4 agreement, also accept a sweep of the M5 extreme followed by a close back through it and an M1 confirmation through the rejection candle. |
| LocalRange15 | Keep round 19. In high volatility, also trade an M1 break of the preceding 15-minute range that closes back inside on the next candle. The last completed M15 and M30 bodies must agree with the original breakout. These additional signals may occur without H1 and H4 agreement. |

High volatility means M1 ATR14 of at least $2 per ounce. The expert builds M5, M15 and M30 from closed M1 bars. The original plan has priority on a shared minute. All modes trade both ways from 09:00 to before 19:00 broker time on weekdays. A stop and take profit are required. Maximum holding time is 30 minutes with a 19:30 cutoff.

Each ticket budgets 0.10% of the lower of balance and equity, subject to minimum size and downward rounding. Two positions are possible. `InpDeviationPoints=10` and `InpFeeUSDPerOz=0.07` provide sizing reserves. Set realistic execution costs separately in the tester. Slippage and stop gaps can exceed these reserves.

The release includes `REPORT.md`, `daily.csv` and the frozen research outputs. The comparisons were performed in Python. The compiled expert has not been run in the native MT5 tester.
