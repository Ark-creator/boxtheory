# GoldLogic M1 · When does a hedge help?

**Covered retained the highest simulated net, +$146.84.** Test 04 (LossHedge) gave up $5.55 of net profit and reduced maximum equity drawdown from 11.28% to 10.35%. It was the best of the ten experiments by both net and drawdown on the full broker history. **None met the comparison criteria.** Every strategy lost money in February–June and on the second price source at both spreads.

[Interactive comparison](comparison.html) · [Rules fixed before the run](PLAN.md) · [All 156 scenarios](comparison.csv) · [Pass criteria](checks.csv)

## Broker history

The Python simulator replayed XAUUSD-STDc one-minute bars from February 2 through December 22, 2026. Each run started with $1,000 equivalent and 1:500 leverage. Risk per ticket was 0.50% of the lower of balance and equity. Trades were sized down to 0.01 lot increments at one ounce per lot. Costs per ounce were a $0.22 spread, $0.10 slippage on each side and $0.07 round-trip fee. Each trade kept its individual stop, target capped at three times the initial price risk, and 30-minute maximum duration.

The figures below include costs. Trades per day include all 231 sessions. Opposite counts entries against a position already open. A mixed exit means a group contained both buys and sells at the moment the group rule fired. Drawdown measures the worst decline from an equity peak, including unrealized losses. The maximum permitted simultaneous and daily entries were both ten.

| Test and rule | Trades | Per day | Peak open | Opposite | Group exits | Mixed exits | Net | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Covered | 320 | 1.39 | 2 | 0 | 0 | 0 | +$146.84 | 11.28% |
| Independent | 324 | 1.40 | 3 | 0 | 0 | 0 | +$138.04 | 12.45% |
| SwingOverlap | 460 | 1.99 | 8 | 188 | 0 | 0 | −$69.89 | 21.10% |
| 01 · Covered, close at 0.25R | 322 | 1.39 | 2 | 0 | 8 | 0 | +$115.74 | 11.02% |
| 02 · SwingOverlap, close at 0.25R | 427 | 1.85 | 5 | 136 | 57 | 32 | +$0.71 | 14.64% |
| 03 · One hedge at a time | 407 | 1.76 | 3 | 126 | 0 | 0 | +$75.84 | 10.49% |
| **04 · Hedge after a 0.50R loss** | **335** | **1.45** | **2** | **24** | **0** | **0** | **+$141.30** | **10.35%** |
| 05 · Test 04, close at 0.25R | 336 | 1.45 | 2 | 24 | 6 | 0 | +$123.02 | 11.03% |
| 06 · Hedge after a 0.50R gain | 345 | 1.49 | 2 | 37 | 0 | 0 | +$102.46 | 13.96% |
| 07 · Test 06, close at 0.25R | 348 | 1.51 | 2 | 32 | 39 | 31 | +$93.32 | 12.70% |
| 08 · Test 06, close at 0.50R | 346 | 1.50 | 2 | 34 | 24 | 17 | +$108.68 | 12.59% |
| 09 · Test 06, close at 1.00R | 346 | 1.50 | 2 | 37 | 5 | 0 | +$119.94 | 12.84% |
| 10 · Test 07, add only after a 0.50R gain | 343 | 1.48 | 2 | 36 | 35 | 34 | +$101.03 | 12.66% |

## Three decisions

**When to hedge.** Test 04 opened an opposite position only with a confirmed signal and a net unrealized loss of at least half the planned risk on every existing ticket. For a $5 planned stop, that loss threshold is $2.50. It took 183 buys and 152 sells. The 24 new hedges earned $13.49. Including their original trades, just 9 of the 24 pairs finished positive. The pairs lost $79.20 together. The 24 matching original entries in Covered lost $92.41. These figures describe a group already selected for being underwater.

The full comparison includes later trades. Matching entries by minute and direction, 25 new trades earned $8.33 in total, 10 absent trades had earned $12.39 in Covered, and the 310 shared trades earned $1.48 less. Together those changes reduced net by $5.55 before rounding. Each side was sized by its own stop. In seven of the 24 pairs the second position was larger than the first, reversing the net exposure.

**When to add.** Tests 03–10 blocked a third trade while both directions were present. Same-direction adds required every existing ticket to cover remaining costs. Raising that threshold to half the planned risk in test 10 cut same-side additions from 11 to one versus test 07. Net rose by $7.71, but remained below Covered.

**When to close together.** Group R is the sum of the active tickets' planned stop losses, including modeled costs. With two $5 risks, 0.25R is $2.50 in combined open profit after costs. The first quote of each minute is checked after opening stops, targets and expiries. The check uses the same bid for all buys and ask for all sells, with each ticket weighted by its volume. At least two open positions are required. Previously realized profits are excluded. Each losing exit counts toward the daily three-loss cutoff.

For example, test 07 bought at 17:30 and sold at 17:41 broker time on February 5. At 17:42 the two positions showed $4.04 combined net against a $2.54 threshold. Both closed. Test 07 made 31 mixed group exits. Across all trades it earned $9.14 less than test 06 without group exits. A group target can take profits early and leave losses to individual stops. Under test 05 none of the 24 hedged pairs reached the group target together. All six group exits were same-direction trades.

## Cost, timing and price history checks

Each column or row below is a separate replay with the same starting funds. Periods overlap. Results should not be added together.

| Scenario | Covered | 04 · LossHedge | 07 · Selective, 0.25R |
|---|---:|---:|---:|
| Full sample, $0.32 spread | +$28.41 | −$1.31 | +$1.42 |
| Full sample, doubled slippage and fees | +$38.49 | +$38.60 | −$21.10 |
| February–June, 106 sessions | −$42.81 | −$34.22 | −$20.11 |
| July–December 22, 125 sessions | +$198.26 | +$181.34 | +$115.76 |
| January, 17 earlier sessions | −$7.84 | −$10.95 | −$15.69 |
| July–August broker, $0.22 spread | +$1.23 | +$0.61 | −$32.50 |
| July–August Twelve Data, $0.22 spread | −$123.33 | −$104.69 | −$132.57 |
| July–August broker, $0.37 spread | −$33.90 | −$24.27 | −$36.09 |
| July–August Twelve Data, $0.37 spread | −$47.11 | −$47.11 | −$39.48 |
| Recorded quotes, eight sessions | +$2.85 | +$2.50 | +$2.85 |
| Recorded quotes, entry delayed one second | −$5.98 | −$1.69 | −$5.98 |

November alone supplied $112.61 of test 04's $141.30. The recorded quotes yielded only seven trades for that rule and four with the delay. The alternate source is a second XAU/USD price archive, using a bid proxy and UTC+3 session labels. Both archives use 44 matched dates in July and August. Spread changes can affect signal eligibility as well as costs.

## Scope and audit files

These dates were used in earlier research. Minute bars omit the exact order of intraminute prices, and the replay prioritizes the stop on ties. Drawdown is estimated from common price paths. The replay assumes every group member can close from the same quote with modeled slippage. The expert sends separate ticket closes and retries remaining positions, so actual fills can differ. Version 1.06 is restricted to Strategy Tester. Compilation and mock tests succeeded. The reported returns have not been confirmed by a native MT5 backtest or independent forward test.

- [Trades](trades.csv) includes all 4,659 base-case tickets across 13 configurations. Filter by test before adding profits. Side 1 is buy and −1 is sell.
- [Sequences](sequences.csv) follows each run of trades from the first opening until flat. The last column gives the matching first entry in Covered when present.
- [Group closures](groups.csv) records trigger quotes, sides, thresholds and group proceeds across all scenarios. Select the base scenario for the first table.
- [Change versus Covered](versus-covered.csv) reconciles additional, missing and shared trades. [Monthly results](months.csv) shows when returns arose.
- The source project reproduces the files with `scripts/research/m1_group.py` and `scripts/research/m1_group_html.py` using the pinned local archives. The three earlier controls were checked against version 1.05. The raw price archives are excluded from the release.
