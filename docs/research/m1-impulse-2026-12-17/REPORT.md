# Gold M1 at 1:500 · momentum and exit comparison

**More frequent trading did not improve the result reliably.** Of 36 combinations, only the 15-minute failed breakout with a trailing stop met all the development requirements. On a $1,000 simulation it made $31.08 on the full broker sample. The separate July–August replay lost $16.42 with 2.41% drawdown. Both the profitability and drawdown checks failed. Keep this version in Strategy Tester.

[Explore all 36 combinations](comparison.html) · [Results CSV](comparison.csv) · [Study plan](PLAN.md) · [Selection](selection.json) · [Checks](validation.json)

## What leverage changed

The connected terminal reported 1:500 leverage and **USC** as the account currency. This study treats $1,000 as **100,000 USC**. It does not use the account's balance. For XAUUSD-STDc, one lot represents one ounce. A read-only MT5 calculation at an ask of $3,679.36 returned 735.87 USC, about $7.36 margin for one lot. A $1 favorable price move on that lot returned 100 USC before costs. The buy and sell estimates for 0.1, 1 and 10 lots agreed with one ounce per lot divided by 500 for the margin calculation at each quote. [MetaQuotes explains margin in account currency](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcmargin_py) and [the leveraged CFD formula](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants).

| Same 15-minute trailing strategy | 1:100 | 1:500 |
|---|---:|---:|
| Peak estimated margin | $18.34 | $3.67 |
| Rejected for insufficient margin | 0 | 0 |
| Median lot size | 0.26 | 0.26 |
| Full broker net | +$31.08 | +$31.08 |
| Maximum equity drawdown | 1.66% | 1.66% |

At 0.10% of the lower of balance and equity, the initial planned stop budget was $1 per ticket. The simulation reserves both adverse fills and estimated fees and rounds volume down to the broker's 0.01-lot step. It skips a trade if it cannot afford the minimum size or the estimated margin plus the immediate marked loss. Margin is the sum of entry quote times remaining lots divided by leverage in this one-ounce model. It drops after a partial exit. The simulation aborts at a modeled 20% margin level. It does not reproduce tiered margin, future broker rule changes or liquidation. Gaps can exceed the stop budget. Increasing lots would increase dollar gains and losses for the same price change.

## Results with costs included

The broker replay covers 73 weekdays from September 7 through December 16, 2026, including development. Each row starts from $1,000. Day averages include dates with zero trades. A partial close is part of the original ticket.

| Entry and exit | Trades | Per day | Net | Equity drawdown | Doubled slippage and fees |
|---|---:|---:|---:|---:|---:|
| Round 19, fixed 2R | 97 | 1.33 | +$38.32 | 0.47% | +$29.54 |
| Local 15, fixed 2R | 258 | 3.53 | +$36.24 | 1.72% | +$16.75 |
| **Local 15, trailing 2R** | **265** | **3.63** | **+$31.08** | **1.66%** | **+$7.94** |
| Local 15, half at 1R | 264 | 3.62 | +$28.38 | 1.85% | +$7.33 |
| Local 15, half and trail | 268 | 3.67 | +$26.71 | 1.77% | +$5.16 |
| Volatility breakout, fixed 2R | 104 | 1.42 | +$39.15 | 0.47% | +$29.86 |
| Volatility breakout, fixed 3R | 102 | 1.40 | +$38.62 | 0.66% | +$29.67 |
| Momentum continuation, fixed 2R | 174 | 2.38 | +$7.49 | 1.14% | −$2.42 |

**Trailing stops** reduced full-period drawdown by 0.06 percentage points against Local 15 with fixed exits. They also reduced profit by $5.15. Of 265 trades, 148 were buys and 117 sells. There were 231 stop adjustments. Of the 169 stop exits, 40 used an adjusted stop. Other exits were 85 targets and 11 timeouts. Sizes ranged from 0.05 to 0.47 lots. It traded on 70 weekdays, with no second ticket added in this particular replay.

**Partial profits** on Local 15 realized $64.81 on 114 half exits. That figure is already included in the $28.38 net result after the remaining portions and other trades. Taking half off reduced total profit versus the fixed exit. **Momentum** added trades but lost money with doubled slippage and fees. The **breakout** with a 2R cap earned only $0.83 more than round 19 over all 73 days and lost $18.71 on the earlier feed.

## Validation of the selected strategy

Every row resets the simulated account. The recorded quotes overlap the December M1 sample. Their results cannot be added together.

| Sample | Trades | Net | Equity drawdown | Stressed net |
|---|---:|---:|---:|---:|
| Sep 7–Nov 30, development | 228 | +$30.80 | 1.66% | +$7.85 |
| Dec 1–16 M1 | 37 | +$0.27 | 0.49% | +$0.06 |
| Dec 4–15 recorded bid/ask quotes | 26 | +$3.08 | 0.53% | +$1.02 |
| July–August Twelve Data | 122 | −$16.42 | 2.41% | −$17.66 |

Delaying tick entry by one second gave $2.40 across 24 trades. The broker M1 proxy uses a $0.22 spread per ounce, the median of the available broker session ticks. A later read-only quote showed $0.32. Applying that wider spread to the complete broker sample reduced net to **$14.49** on 250 trades. This is a sensitivity test based on one quote. The separate provider uses $0.37 and a UTC+3 calendar proxy. M1 and tick replays include $0.10 per ounce slippage each way and $0.07 per ounce round-trip fees, prorated for partial exits. Stress doubles slippage and fees, including the sizing reserves.

## How the comparison was run

- The development screen required at least two trades per weekday on average, positive base months and net results under both cost assumptions, with equity drawdown at most 2% under each. The prior Local 15 fixed strategy narrowly missed at 2.031% stressed drawdown. The breakout with a 3R cap had the best lower profit across the two cost settings but missed the frequency requirement. Extra diagnostic comparisons did not replace the selection. All windows were inspected in prior studies. There is no untouched forward sample.
- Round 19 combines quiet moving-average rejections with failed afternoon range breaks. Local 15 adds failed breaks of the prior 15 M1 bars throughout the session. New volatility and momentum entries require H1/H4 trend alignment. A breakout must clear 20 prior minutes with a range at least 1.5 times the preceding ATR14, a body at least 60% of the range, and a second directional close farther along. Momentum requires aligned completed M5 and M15 candles and a one-minute countertrend candle followed by a close through its extreme with a body at least half an ATR.
- Initial targets use two or three times the quote-to-stop distance, capped before opposing levels. Management uses the actual simulated fill to the original stop as one R. Starting the next minute, the first executable quote must show at least 1R of open profit. A half exit rounds down to the volume grid once. A trailing stop moves one initial R behind the mark and never loosens. Existing bracket hits and the 30-minute limit have priority. For OHLC bars, stops win ambiguous ties. Equity drawdown includes open exposure with conservative intraminute extrema. Recorded tick marks use quote order.
- An implementation check found the native expert also verifies the distance to the unchanged target before moving a stop. The replay now does so too. Recomputing all configurations reduced some update counts, including 232 to 231 for the selected full broker replay. All trade counts, dollar results, drawdowns and the selected configuration were unchanged. The original development hash was `49def7b871b0c17527586001b60f8afc966b3f4961411fb575ef12cf267d30cf`.
- These are Python backtests. The tester-only expert compiled with zero warnings and errors. Offline signal comparisons matched 421,200 decisions. Execution mocks covered all six exit modes. Native tester execution remains unverified. No real or demo orders were sent.
- From the repository with private market archives, run `python -B scripts/research/m1_impulse_study.py --check --fixtures` followed by `node scripts/research/render_m1_impulse.cjs` to regenerate comparisons. This release contains no account credentials or raw market files.
