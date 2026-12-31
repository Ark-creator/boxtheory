# GoldLogic M1 · 30 MT5 experiments

**None of the 30 new variants passed all the checks.** Keep real-money trading off. Eleven earned money in the 231-session candle simulation. Only L19, L20 and L21 earned money in each of the three separate 2026 periods. All 30 lost money on the earlier 80-session check. The best two-month finish among the new trials was $1,227.45, well below $2,000.

[Interactive comparison](index.html) · [All 34 configurations](summary.csv) · [Fixed rules and evaluation plan](PLAN.md)

## Does adding sooner help?

L21 kept E06's confirmed entries, structural stop, adaptive target and 0.50% planned risk per trade. It allowed another trade when every existing position faced the proposed direction and had earned at least 0.25 of its initial risk after estimated exit costs. E06 required 0.50. For a position with $5 planned risk, those thresholds are $1.25 and $2.50. Each addition still needed a separate entry signal.

The [February–June ranking](development.csv) chose L21 before the subsequent comparisons. The score deducted $10 per percentage point of equity drawdown from simulated net profit. The selection required 40 trades and both buy and sell entries. These prices have appeared in earlier studies, so this is a retrospective comparison.

| Historical run | E06 net | L21 net | L21 max equity drawdown |
|---|---:|---:|---:|
| February–June 2026, 106 sessions | +$118.79 | +$180.96 | 9.70% |
| July–October, 88 sessions | +$3.35 | +$5.35 | 9.15% |
| November–December 22, 37 sessions | +$116.12 | +$114.87 | 5.72% |
| February 2–December 22, continuous | +$252.00 | +$323.84 | 9.70% |
| Same continuous run, spread 0.32 | +$201.59 | +$282.82 | 10.60% |
| Same continuous run, doubled fees and slippage | +$115.96 | +$177.23 | 15.62% |
| Earlier 2025 sample, 80 sessions | −$77.09 | −$60.60 | 12.46% |
| Recorded quotes, December 4–24, 2026 | −$5.47 | −$21.30 | 3.79% |

Each row starts at $1,000. Separate fresh starts change lot sizes and do not add to the continuous result. Costs are included. [2026 candle runs](candles.csv) · [2025 runs](older.csv)

**Two days explain most of the apparent improvement.** March 18 and 19 contributed $63.15 of the $71.84 difference on the original paths. As a sensitivity check after selection, we excluded entries on both dates for both models, kept price history intact and recalculated all subsequent position sizes. E06 earned $120.35 and L21 earned $122.10. The advantage shrank to $1.75, and L21 drawdown rose to 11.80%. The original results retain both days. [Counterfactual runs](concentration.csv) · [Daily difference](daily-difference.csv) · [Matched positions](match-L21-E06.csv)

L21 closed 432 trades including 191 buys, 241 sells and 48 additions, averaging 1.87 entries per session. It won 166 trades, or 38.43%. Modeled costs totaled $255.53. The maximum simultaneous count increased from three to five and peak combined initial stop exposure rose from 1.48% to 2.46%. The ten-slot ceiling was never needed by L21. The 14:00–18:59 broker band supplied 237 entries and $294.76 of net profit. The 09:00–13:59 band supplied 195 entries and $29.09. L21 has no earlier entries. [Session attribution](sessions.csv) · [Full base trade ledger](trades.csv)

## The one- and two-month goal

| L21 window | Starts | Median end | Best end | Worst end | Losing starts | Doubled |
|---|---:|---:|---:|---:|---:|---:|
| One month | 210 | $1,006.88 | $1,180.75 | $939.79 | 89 | 0 |
| Two months | 189 | $1,014.82 | $1,194.57 | $928.38 | 61 | 0 |

L20 had the highest median two-month balance among the new variants at $1,018.43. L23 had the single best finish at $1,227.45. No control or experiment doubled the account in either period. The 13,566 restarts include the four controls. These overlapping windows share price data, so their counts do not establish independent probabilities. The daily balance ceiling also ruled out a temporary doubling between closes under the model. [Window summary](window-summary.csv) · [All restarts](windows.csv) · [238 direct replay checks](window-audit.csv)

## What the five groups showed

| Group | Positive full-period net | Strongest 2026 net | Finding |
|---|---:|---:|---|
| Liquidity sweeps | 0 of 6 | L02 −$181.18 | L06 earned $27.55 on six recorded-quote trades but lost $182.78 on 113 candle trades. |
| Volatility expansion | 1 of 6 | L12 +$2.57 | Waiting for a retest reduced activity to 68 trades. The median two-month result was below break-even. |
| Session-specific entries | 1 of 6 | L16 +$40.37 | Rotating entries by band earned a small profit with 18.83% drawdown. The same fixed mix lost money in each separate band. |
| Position management | 6 of 6 | L21 +$323.84 | Raising the add threshold to 1R produced the best median two-month result. The L23 trailing rule made 268 stop updates and 27 trailing exits. |
| Market conditions | 3 of 6 | L29 +$65.83 | Filtering to directional periods in L28 kept drawdown below 10%, but its four recorded-quote trades offer little evidence. |

The most active variant, L03, averaged 3.99 trades per day. It lost $477.50 and suffered 51.87% drawdown. That test gives no support for pursuing frequency on its own.

## Tick execution and risk

The broker archive contains 6,416,280 bid and ask updates. Rebuilding bid candles matched 20,474 M1 bars and tick volumes. All 15 days covered the 840-minute entry window. Fixed bands represent approximate Asian, London and New York activity on the broker clock. No daylight-saving conversion was assumed. The 2025 check used August 25 through December 31 with 12 dates excluded for gaps and subsequent warmup. The uncertain H4 close was set to both recorded daily extremes. Neither change affected the 34 signal sets.

| L21 decision offset | First eight sessions | Next seven sessions | All 15 sessions | Trades in all 15 |
|---|---:|---:|---:|---:|
| First quote | +$10.96 | −$32.06 | −$21.30 | 22 |
| 250 ms | +$16.17 | −$32.01 | −$16.14 | 21 |
| 500 ms | +$1.92 | −$32.00 | −$30.19 | 20 |
| 1,000 ms | +$5.63 | −$32.36 | −$26.88 | 21 |

The continuous first-quote run included 11 buys and 11 sells. Thirteen losses exceeded the planned 0.50% budget when the first executable quote crossed the stop. The worst was 0.5492%. On identical dates, the candle simulation already lost $19.52 before switching to recorded quotes. Trading costs cannot explain the entire loss. L06 was the only new variant positive in both splits at every base-cost offset. It failed both longer histories.

[Coverage](coverage.csv) · [816 quote runs](ticks.csv) · [First-quote comparison](matched-dates.csv) · [Recorded-quote ledger](tick-trades.csv) · [Rejection counts](tick-decisions.csv)

## Limits and reproducibility

All results are offline Python simulations using MT5 XAUUSD-STDc data. Sizing assumes one ounce per lot and 1:500 modeled leverage. The 0.50% budget is based on the lower of equity and balance. Base spreads are 0.22 on candles and observed on quotes. Assume 0.10 slippage per side and 0.07 round-trip fees per ounce. Drawdown includes modeled unrealized losses. Candle order is uncertain within a minute. Execution offsets measure when the strategy first checks a price after the minute boundary. A separate [MT5 real-tick test with execution delays](https://www.metatrader5.com/en/terminal/help/algotrading/testing) remains necessary to assess native broker fills.

The tester-only expert v1.10 implements L21 and the four controls. The other 29 new strategies are research simulations. The prior isolated native startup required a configured account, and no separate demo was available. No live account was changed. No trades were sent. Compilation and source checks cannot demonstrate profitability. Keep the rules fixed for the next unseen sample and compare E06 and L21 on the same demo quotes before changing risk.

The release contains the expert, presets and reports. In the project workspace, the pinned private archives support these offline commands.

```powershell
$python = 'mt5_bridge\.venv\Scripts\python.exe'
& $python -B scripts/research/m1_lab.py
& $python -B scripts/research/m1_lab_attribution.py
& $python -B scripts/research/test_m1_lab_features.py
& $python -B scripts/research/test_m1_lab_rules.py
node scripts/research/verify_m1_execution.cjs --evidence
```
