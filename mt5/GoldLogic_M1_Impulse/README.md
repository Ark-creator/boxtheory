# GoldLogic M1 Impulse · MT5 Strategy Tester only

**The higher-frequency trailing configuration failed validation.** It lost $16.42 on a separate $1,000 July–August simulation. This experimental expert rejects demo and real accounts outside Strategy Tester. It does not replace the earlier robots.

Open `comparison.html` in a browser to inspect the 36 development runs. The release includes `REPORT.md`, `comparison.csv`, the study plan, raw summary metrics, source files and the compiled expert. Market history and account details are excluded.

## Running a comparison in MT5

1. Extract the release. From MT5 **File → Open Data Folder**, copy the included `MQL5/Experts/GoldLogic_M1_Impulse` folder into the matching Experts directory. Keep all five headers with the source.
2. Refresh Navigator. In **Strategy Tester** choose **GoldLogic_M1_Impulse**, **M1**, a bid-based XAU/USD symbol and **Every tick based on real ticks**. Check the available history and the Journal. The expert requires a non-FIFO hedging tester account. The modeled symbol was XAUUSD-STDc with a one-ounce contract, 0.01 lot step and 0.01 price point.
3. The study used **1:500** and $1,000 USD equivalent. In a USC-denominated simulation the equivalent starting amount is 100,000 USC. Check the tester currency and actual contract before comparing. Different leverage logs a warning and uses the tester's actual margin rules. Keep dates, spread, fees, delay and other conditions consistent when comparing models. [MetaQuotes describes the tester settings](https://www.metatrader5.com/en/terminal/help/algotrading/testing).
4. Defaults are `Baseline19` and `Fixed2R`. To reproduce the selected higher-frequency rules choose **Local 15** and **Trail, 2R cap**. Keep new dates separate from the development and comparison samples.

## Inputs

| Entry | Effect |
|---|---|
| Baseline19 | Slow SMA pullbacks and afternoon reversals confirmed on M15 and M30 |
| Local15 | Add failed 15-minute range breaks throughout the session |
| Breakout | Add directional volatility expansion through a 20-minute boundary |
| Momentum | Add continuation after a countertrend candle when M5 and M15 agree |
| Both | Add expansion and continuation to Baseline19 |
| Active | Add expansion and continuation to Local15 |

The six exit choices are Fixed2R, Trail2R, Half2R, HalfTrail2R, Fixed3R and HalfTrail3R. All have initial stops and targets. The target cap uses the quote-to-stop distance, shortened before opposing levels. R for managing a filled ticket is the distance from its actual fill to its initial stop. At the first quote of each later minute, a favorable move of at least 1R enables the selected adjustment. A partial exit closes half rounded down to the 0.01 step once, if both portions meet minimum size. A trailing stop tightens to 1R behind the executable quote. Both modes together take the partial first. Maximum holding time is 30 minutes, with a 19:30 broker-time cutoff.

The per-ticket risk budget is fixed at 0.10% of the lower of balance and equity. Up to two same-direction tickets may be open. The second requires a new setup after three minutes with the original ticket ahead by 0.25R. New entries stop after eight openings or three fully closed losing positions each broker day. Gaps can exceed the planned stop amount.

`InpFeeUSDPerOz=0.07` and `InpDeviationPoints=10` reserve costs for sizing. They do not impose a particular execution cost. Set the tester costs independently. Uncertain execution can halt the expert. Check the Journal for rejected changes or closes. The historical report is based on a Python replay, with signal parity checks and mock execution tests. Native MT5 execution remains unverified.
