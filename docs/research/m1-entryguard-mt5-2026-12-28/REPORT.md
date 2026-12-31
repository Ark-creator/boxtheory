# Do stricter gold entries improve consistency?

**Keep G15D4 as the benchmark and E03 as a research candidate. Keep live trading off.** E03 led the count of profitable 42-session scenarios at both cost levels in two separate sets of price paths. Its combined advantage was 14 paths out of 1,152, or 1.2 percentage points. The standard-cost median was still a loss of $3.12. None of the five candidates made money on the recorded December quotes under any execution schedule.

**E02 had the highest historical profit and lowest historical drawdown at standard costs.** It earned $356.48 on $1,000 over 231 sessions with a 4.95% drawdown. Its net fell $43.35 behind G15D4 at higher costs. Applying all three filters at once reduced standard-cost profit and increased drawdown under either exit rule.

[Interactive dashboard](index.html) · [Plan and rules](PLAN.md) · [Eight checks](checks.csv) · [Recorded quotes](quotes/QUOTES.md) · [Gap risk](gaps/GAPS.md)

## What changed

We kept the same buy and sell opportunities and tested whether to skip some of them. E01 rejects trades against an established trend using the last hour of M1 closes and completed M15 and M30 candles. E02 avoids buying in the upper half or selling in the lower half of a choppy range while preserving breakouts. E03 requires a confirming candle when 10-minute momentum reverses the preceding 20-minute move. All three use information available when the trade is proposed.

G15D4 can trail all entries after a gain of 1.75 initial risk distances. GJ4 keeps the original protective stop during sustained directional moves except those classified as shocks. E01–E04 use G15D4 exits. E04 and E05 combine the three entry rules, with E05 using GJ4 exits. Every variant retains the original sizing rules and 4× gross ceiling.

## Historical trading

We simulated XAUUSD-STDc from saved MT5 data in Python. The full historical test covers February 2 through December 22, 2026. Profits are hypothetical US dollars after modeled costs. Drawdown is the largest percentage drop from peak equity. Each July restart starts fresh at $1,000.

| Strategy | Trades, standard | Net, standard | Drawdown | Net, higher costs | Drawdown, higher costs | July net, standard / higher |
|---|---:|---:|---:|---:|---:|---:|
| G15D4 | 371 | +310.32 | 6.12% | +243.20 | 4.92% | +65.54 / +3.73 |
| GJ4 | 374 | +329.15 | 5.59% | +252.79 | 5.20% | +24.07 / +21.97 |
| E01 · Trend | 336 | +240.93 | 6.18% | +133.31 | 7.84% | +20.83 / −5.61 |
| E02 · Range | 338 | +356.48 | 4.95% | +199.85 | 5.20% | +47.57 / +29.27 |
| E03 · Reversal | 363 | +336.38 | 6.12% | +216.95 | 5.26% | +43.73 / +8.45 |
| E04 · All | 301 | +230.25 | 6.53% | +197.72 | 5.56% | −4.73 / +12.48 |
| E05 · All with GJ4 exits | 304 | +278.74 | 6.60% | +254.08 | 4.84% | −11.55 / −10.38 |

E03 made 113 buys and 250 sells, averaging 1.57 trades per session. Its 2025 replay lost $3.91 at standard costs and $21.24 at higher costs over 80 sessions. Over 84 overlapping 42-session restarts, it was profitable in 43 at standard costs and 39 at higher costs. Median gains were +$10.67 and −$2.56 respectively. Only two of these restarts fit back to back without overlap.

[All 56 accounts](history.csv) · [Rolling summary](window-summary.csv) · [All restarts](windows.csv) · [Trade ledger](trades.csv) · [Stop movements](stops.csv)

## How skipping trades changed the result

At standard costs, E02 rejected 115 proposals. Only 29 of those would have become actual G15D4 trades. Of those, 13 lost and 16 won. Skipping them directly cost $26.85. The net benefit came from how the account subsequently sized positions and which other trades it could take.

| Change in full-period net | Effect of skipped trades | Sizing on shared trades | Other changes in fills | Total change |
|---|---:|---:|---:|---:|
| E02 vs G15D4, standard | −26.85 | +31.47 | +41.55 | +46.17 |
| E02 vs G15D4, higher | −1.00 | −6.07 | −36.28 | −43.35 |
| E03 vs G15D4, standard | −4.01 | +30.37 | −0.30 | +26.07 |
| E03 vs G15D4, higher | +7.11 | +6.73 | −40.09 | −26.25 |

All shared trades had matching entry and exit prices, initial stops, targets and times. Totals use full precision. An additional 140-account spread check kept all settings fixed while moving the candle spread by up to two cents either way. E02 beat G15D4 at all five standard-cost spreads in the full period and underperformed it at all five after the July restart.

[Attribution for 40 comparisons](effects.csv) · [Trades unique to either account](unique-trades.csv) · [Spread checks](spread.csv)

## Consistency on simulated prices

A path counts as a success only when the account earned money at both costs on the same prices. The stricter column also requires gains in both 21-session halves under both costs. No account reset occurs halfway.

| Strategy | Primary / 576 | Earlier / 576 | Total / 1,152 | Both halves / 1,152 | Combined median net, standard / higher | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|
| G15D4 | 234 | 189 | 423 | 170 | −2.98 / −0.23 | 8.96% |
| GJ4 | 203 | 168 | 371 | 140 | −7.49 / −3.19 | 8.88% |
| E01 | 213 | 185 | 398 | 150 | −7.26 / −2.34 | 8.85% |
| E02 | 236 | 190 | 426 | 156 | −4.35 / −0.15 | 9.57% |
| E03 | 240 | 197 | 437 | 176 | −3.12 / +0.75 | 9.06% |
| E04 | 225 | 192 | 417 | 163 | −6.04 / −1.18 | 8.82% |
| E05 | 199 | 168 | 367 | 150 | −8.32 / −2.76 | 9.50% |

The primary set uses 32 draws of five-session blocks and 16 pairs of nonoverlapping 21-session blocks from July onward. Each draw has twelve related market transformations. E03 earned money at both costs on 148 of 384 short-block paths and 92 of 192 long-block paths, versus 147 and 87 for G15D4.

After seeing G15D4's count change from 189 in the prior study to 234 on the new paths, we reran every model against the earlier 576 paths without changing settings. All earlier price fingerprints and 2,304 benchmark accounts matched. The additional comparison leaves the eight primary scores unchanged.

Across the two sets, E03 gained 36 profitable paths and lost 22 versus G15D4. Grouping the 12 related conditions per draw, it led on 23 draws, fell behind on 15 and tied on 58. The paths reuse historical prices. Their results depend on the chosen mix of scenarios and cannot estimate the probability of future profit.

[Primary results](results.csv) · [Earlier path replay](previous-results.csv) · [Stability by design](stability.csv) · [Related draws](draw-groups.csv) · [Conditions](conditions.csv)

## Where the strategies still struggle

Each condition below includes 96 related paths across the two sets. Counts show profitable paths at both costs. All five candidates had negative standard-cost median profits under downward pressure, quiet ranges and random direction.

| Simulated movement | G15D4 | E01 | E02 | E03 | E04 | E05 | E03 median net, standard / higher |
|---|---:|---:|---:|---:|---:|---:|---:|
| Downward pressure | 27 | 23 | 21 | 27 | 23 | 19 | −17.22 / −6.36 |
| Quiet range | 23 | 15 | 26 | 23 | 17 | 17 | −9.55 / +2.27 |
| Random direction | 18 | 18 | 20 | 19 | 22 | 20 | −25.15 / −17.47 |
| Rally then decline | 31 | 35 | 31 | 29 | 34 | 27 | −5.15 / +0.81 |
| Decline then rally | 26 | 28 | 27 | 30 | 31 | 20 | −11.84 / +6.91 |

**The $4,000 target remains unsupported.** Across these seven strategies, the highest balance with all positions closed during any 42-session simulation was $1,295.26. The corresponding high in historical restarts was $1,085.89.

## Quotes, exposure and next steps

The 15-session replay used 6,416,280 saved bid and ask quotes from December 4–24 with their observed spreads. Each strategy ran one fixed and 64 variable delay schedules at each cost level. E03 lost $13.64 in the main replay. Its median losses with variable delays were $14.20 at standard costs and $17.89 at higher costs. All 910 accounts lost money. Timing variations repeated the same dates.

Each account began with $1,000 and modeled leverage of 1:500. We used one ounce per lot with increments of 0.01. The planned risk ceilings were 3.5% per ticket, 4% combined and 4% daily. Standard candle spread, adverse movement per fill and round-trip fees per ounce were $0.22, $0.10 and $0.07. The higher-cost values were $0.32, $0.20 and $0.14. Costs also influence eligibility and position size, so higher-cost runs can trade less and sometimes lose less.

A separate 2% adverse jump at each exposed minute produced a worst immediate equity loss of 8.10% for E03 and 8.06% for G15D4. The test assumes a skipped stop cannot fill at its original price. See the [jump audit](gaps/GAPS.md) and [recorded-quote analysis](quotes/QUOTES.md). Prices can change between order submission and execution, as explained in the [MetaTrader testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing). The [NFA discussion of simulated results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) addresses hindsight, liquidity and slippage.

E03 passed three checks covering full-period drawdown, isolated jump losses and the number of paths profitable at both costs in each design. The other four candidates passed the first two of those checks. Leave the existing demo comparison of G15D4, J18, J12D1 and K03 unchanged. No eligible new demo sessions were available on December 28. The next useful evidence is a fresh recording of 21 and then 42 demo sessions. The study used saved data only. No broker connection or trading took place.

## Verification

We checked all 1,279 full-period proposals and the effect of removing all prices from July onward. Earlier proposals, filters, trades and stop changes were identical. We verified 1,176 rolling accounts, 16,128 simulated price-path accounts, all recorded-quote accounts and their archived controls. Replaying selected paths with the second half removed left the first-half trades unchanged. All 469 M1 tests passed.

For reproduction in the original workspace, use the private archives and the scripts in `scripts/research` beginning with `m1_entryguard_`. Run `history`, `markets`, `quotes` and `gaps` first. Follow with `spread`, `effects`, `verify`, `recheck`, `stability` and `view`. The downloadable package contains the reports and tables. It excludes raw private price archives.
