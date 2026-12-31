# GoldLogic M1 · Do limits on overlapping trades help?

**Keep L21 as a research reference and leave live trading off.** All ten changes earned money on the 231-session 2026 candle history. Every change lost money on the 80 usable 2025 sessions and on the 15 recorded December quote sessions. No change beat L21 on full-history net. The evidence does not support increasing lot sizes or relying on a one- or two-month doubling schedule.

[Interactive comparison](index.html) · [Rules fixed before testing](PLAN.md) · [All ten proposals and four controls](summary.csv)

## Main comparison

A01 limits L21 to two simultaneous positions. Each ticket still needs an independent signal and at most 0.50% of the lower of equity and balance in planned stop risk. An addition requires every active position to be profitable by at least 0.25 times its original planned risk, after estimated exit costs. Positions can be long or short. The strategy never adds an opposite position to an open group. Both variants allow ten entries per day and use modeled 1:500 leverage.

| Metric | L21 reference | A01 two-position cap |
|---|---:|---:|
| Net on February 2–December 22, 2026 | +$323.84 | +$236.91 |
| Maximum equity drawdown | 9.70% | 9.61% |
| Highest combined planned risk at entry | 2.46% | 1.00% |
| Peak simultaneous positions | 5 | 2 |
| Total trades, including additions | 432 | 426 |
| Additions | 48 | 40 |
| Average trades per session | 1.87 | 1.84 |
| Worst daily net | −$21.86 | −$20.25 |
| With March 18 and 19 entries omitted | +$122.10 | +$123.61 |
| January 8–30, 2026, 17 sessions | +$11.49 | +$16.44 |
| August 25–December 31, 2025, 80 eligible sessions | −$60.60 | −$77.18 |
| Recorded quotes, December 4–24, 2026 | −$21.30 | −$21.30 |

The cap substantially reduced simultaneous exposure. It gave up $86.93 for a drawdown improvement of just 0.09 percentage points. Without entries on the two previously identified March dates, A01 beat L21 by $1.51 after lot sizes were recalculated. In December's tick sample, L21 never had more than two open positions. The cap could not change those trades.

Modeling a wider spread of 0.32 lowered A01 net to $197.95 with 10.50% drawdown. Separately doubling fees and slippage yielded $100.26 with 15.93% drawdown. Base candles assume 0.22 spread, 0.10 adverse movement per fill and 0.07 round-trip fee per ounce. Tick runs use observed spreads. Open losses enter drawdown. Peak risk sums original planned dollar losses on open trades at each entry. It cannot bound losses when the price moves beyond a stop.

[84 candle runs](candles.csv) · [5,928 base trade records](trades.csv) · [Monthly net](monthly.csv)

## Other additions and the doubling goal

A09 allowed only confirmed breakouts to add to open winners. It had the highest full-run net among the new proposals at $319.20. It still reached five open tickets and 2.46% peak planned exposure. Its 2025 net was −$60.16, and its 15-session first-quote net was −$21.30. A08 allowed only regular signals to add. It restricted additions to five across the full run, earned $197.17, and lost $4.56 in December's quote sample.

All runs began with $1,000. Across the 14 rules, no account reached $2,000 in 5,586 overlapping one- or two-month windows. The best two-month finish was A01 at $1,200.42. A09 had the highest median two-month finish at $1,018.62. L21's median was $1,014.82 with 61 losing starts out of 189. A01's median was $1,013.79 with 65 losing starts. The windows share price data, so the counts are descriptive.

[Window results](window-summary.csv) · [Every restart](windows.csv) · [98 direct replay checks](window-audit.csv)

## Timing and stop risk

The earlier study delayed the entry decision and then sized a new order. Here the signal, size, stop and target are fixed at the first quote. During simulated transport the market can move and existing tickets can close. The fill uses the last available bid or ask at arrival and the modeled adverse movement. No new trade is exposed before its fill. Time exits and protective exits retain the earlier assumptions. The broker's real behavior is unknown. [MetaQuotes describes order acceptance and execution](https://www.mql5.com/en/docs/trading/ordersend).

| L21 scenario | Requests prepared | Changed quotes rejected | Fills | Net | Stop risk above 0.50% at fill | Worst realized trade |
|---|---:|---:|---:|---:|---:|---:|
| Immediate | 22 | 0 | 22 | −$21.30 | 0 | −0.549% |
| 250 ms after dispatch | 22 | 0 | 22 | −$21.26 | 6 | −0.571% |
| 500 ms after dispatch | 22 | 0 | 22 | −$20.66 | 6 | −0.580% |
| 1,000 ms after dispatch | 22 | 0 | 22 | −$21.12 | 6 | −0.620% |
| 150 ms price check, then 250 ms transport | 29 | 21 | 8 | −$29.73 | 2 | −0.541% |
| 250 ms price check, immediate transport | 32 | 28 | 4 | −$20.01 | 0 | −0.515% |

The expert checks both bid and ask before dispatch. An assumed 150 ms check plus 250 ms transport reduced execution to eight trades. Changed positions and daily limits alter later opportunities, so request counts also change. These durations are hypothetical stress tests. They do not measure this broker's latency. In the immediate simulation, 13 actual modeled losses exceeded the 0.50% plan due to stop crossings, even though none exceeded the plan at fill. At a 1,000 ms delay the maximum estimated stop loss at fill rose to 0.605%.

[252 tick runs](ticks.csv) · [Order requests and outcomes](requests.csv) · [Filled trades](tick-trades.csv)

## Stability and next check

March and November supplied $313.99 of L21's $323.84. Recompounding percentage returns with those two months set to zero left $15.68. A paired five-session block resampling of the old candle results put the middle 90% of L21's advantage over E06 between −$3.88 and +$284.45. Extreme days can be repeated, regimes can be broken up, and endpoint sessions are underweighted. Those figures describe the observed history only. [Method and sensitivity results](stability/README.md)

These are offline replays on reused MT5 XAUUSD-STDc history. The latest local tick archive still ends on December 24. No new live or demo trades were sent, and the previous tester-only expert is unchanged. A separate signed-in demo terminal was unavailable. The next useful comparison is the same fixed rules on newly collected broker sessions and independent [native real-tick execution tests](https://www.metatrader5.com/en/terminal/help/algotrading/testing). Preserve the ten proposed variants as research results. The next demo observation should compare the preselected A01 with L21 and the single-position L19 control before further changes.

## Reproduce in the project workspace

The Python runner uses the existing private archives. The optional demo input reads an already verified archive from the read-only demo collector. It writes a new private folder and cannot place trades. The report package excludes private price history.

```powershell
$python = 'mt5_bridge\.venv\Scripts\python.exe'
& $python -B scripts/research/m1_adds.py
& $python -B scripts/research/m1_adds_stability.py
& $python -B scripts/research/test_m1_adds_rules.py
& $python -B scripts/research/test_m1_adds_stability.py
# After capturing closed sessions with m1_demo_observe.py
& $python -B scripts/research/m1_adds.py --demo $verifiedCaptureFolder
```
