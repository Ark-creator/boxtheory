# Can more gold trades improve net profit?

**We got more trades, but less net profit.** Adding 15-minute failed breakouts raised activity from 1.33 to 3.53 trades per day. It traded on 70 of 73 weekdays and earned $36.24 after estimated costs, $2.08 less than round 19. Estimated peak-to-trough equity drawdown increased from 0.47% to 1.72%. Neither higher-frequency model passed validation.

[Daily results](daily.csv) · [Study plan](PLAN.md) · [Development results](selection.json) · [Replay comparisons](validation.json)

## Full broker replay

September 7 to December 16, 2026, on XAUUSD-STDc M1 including the development period. Each replay starts at a hypothetical $1,000 with 0.10% planned risk per ticket. Frequency includes all 73 weekdays, including those with no entries.

| Measure | Round 19 | Add M5 rejection | Add 15-minute failure |
|---|---:|---:|---:|
| Trades | 97 | 195 | 258 |
| Trades per weekday | 1.33 | 2.67 | 3.53 |
| Active days | 39 | 51 | 70 |
| Buys / sells | 65 / 32 | 85 / 110 | 144 / 114 |
| Take profit / stop loss / time exit | 46 / 43 / 8 | 75 / 94 / 26 | 97 / 140 / 21 |
| Median holding minutes | 10 | 9 | 8 |
| Median lot size | 0.24 | 0.22 | 0.26 |
| Estimated spread, slippage and fees | $11.96 | $21.67 | $32.01 |
| Net profit | $38.32 | $31.81 | $36.24 |
| Net per trade | $0.40 | $0.16 | $0.14 |
| Maximum equity drawdown | 0.47% | 0.90% | 1.72% |
| Net with double slippage and fees | $29.54 | $18.43 | $16.75 |

The busiest model generated 161 additional tickets. Its estimated trading costs increased by $20.05. It made more money in September, October and December but gave up $10.43 of November profit. Exposure and daily limits mean new entries can also displace later ones. Comparing complete replays accounts for those changes.

## Did every trade have protection?

Yes. The replay checked that each position had a positive stop and target on the correct sides. The stop uses the wider of 1.2 times M1 ATR14 or the distance to the five-minute swing plus 0.25 ATR. The target is at most twice the initial quote-to-stop distance, shortened before the nearest opposing level from the previous 60 minutes, six completed hours or previous day. The strategy skips any trade with less than 1 to 1 reward to risk after rounding. It exits at 30 minutes or 19:30 broker time if neither price has traded.

In round 19 the median stop was $3.84 per ounce and the median target was $7.64 per ounce from the entry quote before slippage. Of 97 targets, 77 used twice the stop distance and 20 were closer. These are price moves, separate from the dollar exposure. The 0.10% sizing rule starts with a $1 ticket budget. At this setting, even 97 consecutive hypothetical full winners at +0.20% apiece, compounded without costs, would grow $1,000 to about $1,214. Doubling in three months would require about 26% compounded monthly.

The observed contract represents one ounce per lot. Size uses the smaller of balance and equity, reserves costs, rounds down to the 0.01 lot step, and skips below minimum. All models keep the eight-entry limit and stop new entries after three losses per day. Round 19 never exceeded five trades in a day. A second ticket requires a new same-direction setup, three minutes of separation, and at least 0.25 times the first ticket's risk in floating profit. Gaps can exceed the stop budget.

## Did the improvement carry over?

Each comparison resets to $1,000. December ticks overlap the December M1 sample. Never add their results together.

| Check | Round 19 | Add M5 rejection | Add 15-minute failure |
|---|---:|---:|---:|
| Dec 1–16 M1 | +$0.46 / 8 trades | −$2.39 / 20 | +$3.57 / 37 |
| Dec 4–15 recorded bid/ask quotes | +$0.52 / 5 | −$4.08 / 13 | +$3.09 / 26 |
| Same quotes with one-second delay | −$1.18 / 3 | −$7.84 / 13 | +$1.21 / 24 |
| Jul–Aug separate feed | −$11.88 / 31 | −$23.90 / 60 | −$12.04 / 121 |
| Separate feed equity drawdown | 1.63% | 2.59% | 2.22% |

The 15-minute addition had the best December result of the three. Both earlier months were negative. It also exceeded the 2% development drawdown limit under doubled fees and slippage. The M5 addition lost money on every comparison period. No increase in risk or live deployment is supported by these tests.

## All ten ways of increasing activity

During development from September 7 to November 30, all candidates retained round 19 entries when signals overlapped. None earned more net profit than the original. The study froze the qualifying entry set with the highest lower profit across base and stressed costs, plus the busiest model for comparison.

| Additional condition | Trades per day | Net | Stressed net | Worse equity drawdown |
|---|---:|---:|---:|---:|
| Round 19 control | 1.46 | $37.89 | $29.57 | 0.47% |
| Allow morning failures | 1.67 | $31.84 | $23.17 | 0.67% |
| Add 15-minute afternoon range | 1.51 | $32.94 | $24.56 | 0.62% |
| Accept M15 or M30 for afternoon failures | 1.80 | $32.31 | $22.99 | 0.64% |
| Allow volatile SMA100/200 pullbacks | 1.90 | $24.81 | $15.94 | 0.92% |
| Add SMA25/50 pullbacks | 2.54 | $19.72 | $8.84 | 0.95% |
| Reclaim a 20-minute extreme | 3.05 | −$4.53 | −$18.06 | 2.41% |
| Retest a breakout in the trend direction | 1.95 | $18.78 | $10.20 | 0.82% |
| **M5 rejection with H1 and H4 alignment** | **2.87** | **$34.20** | **$21.70** | **0.90%** |
| **15-minute range failure using M15 and M30 throughout the session** | **3.62** | **$32.56** | **$15.54** | **2.03%** |
| Combine four additions | 2.77 | $6.75 | −$2.45 | 1.91% |

## Limits and verification

The Python replay assumed $0.22/oz spread on broker M1 and $0.37 on the earlier Twelve Data feed with a UTC+3 calendar proxy. Recorded ticks used observed bid and ask. Adverse slippage was $0.10/oz each way and the round-trip fee was $0.07/oz. Stress doubled both reserves and execution costs except spread. Monetary cost estimates use executed volume, including one spread per round trip, and are already reflected in net profits. The model omits margin, account conversion and server-side execution effects. M1 drawdown includes open positions and conservatively orders intraminute extremes within the brackets. Stop takes precedence on ambiguous bars.

All periods had been inspected in earlier studies. The small tick sample, feed differences and repeated testing limit what can be inferred about future returns. The MT5 tester expert compiled with zero warnings or errors. Translated signal logic matched 140,400 decisions for the two additions. Execution checks used mocks. No native MT5 backtest or orders were run.

Run `python -B scripts/research/m1_activity.py --check --fixtures` with the project's private archives to reproduce the frozen comparison. The CSV uses broker dates and includes zero-trade weekdays. Its columns identify round 19 as `round19`, M5 rejection as `reject5`, and the busier 15-minute failure as `local15`.
