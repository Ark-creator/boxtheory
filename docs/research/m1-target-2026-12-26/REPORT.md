# Could $1,000 reach $2,000 in one or two months?

**No simulation reached $2,000.** At the base spread, the best one-month ending balance was $1,160.26 (trial 09). The best two-month balance was $1,219.20 (trial 07). These were the best outcomes found after comparing ten rules and two benchmarks over the same historical sessions.

[Explore every start date](windows.html) · [Trial plan](PLAN.md) · [Window summaries](window-summary.csv) · [All base windows](windows.csv) · [Cost sensitivity](window-spreads.csv)

## How the highest-earning rule performed

Trial 07 kept Covered's regular entry rules, extended the 30-minute limit to 60 minutes and raised the profit target cap from three to four times the entry-to-stop distance. Nearby support and resistance still shortened targets. An open trade closed by 19:30 broker time even if less than 60 minutes had elapsed.

| Fresh $1,000 account | One month | Two months |
|---|---:|---:|
| Complete windows | 210 | 189 |
| Reached $2,000 | 0 | 0 |
| Best ending balance | $1,152.78 | $1,219.20 |
| Median ending balance | $1,006.74 | $992.13 |
| Worst ending balance | $920.21 | $917.46 |
| Windows ending below $1,000 | 95 | 103 |

Two starts tied for the best two-month result, September 21 and 22, 2026. The same 72 trades occurred in both. The September 22 start ran through November 21. November alone generated $158.58 of the $228.29 net profit in the separate full-history simulation. The calendar windows overlap, so adjacent results can share almost all their trades. The observed counts cannot establish the probability of success on future dates.

Turning $1,000 into $2,000 in one month requires 100% growth. Equal compounded gains over two months would have to be about 41.42% per month. The tests kept planned risk at 0.50% per position. No increase in leverage, trade risk or deposit was used to reach for that goal.

## Ten changes and two controls

Each full run starts at $1,000 equivalent on February 2 and ends December 22, 2026, covering 231 broker sessions. All results include simulated spreads, adverse fills and fees. The last column uses fresh accounts for each two-month period. Drawdown measures a decline from peak simulated equity, including open positions.

| Rule | Trades | Win rate | Costs | Net | Max drawdown | Median two-month end |
|---|---:|---:|---:|---:|---:|---:|
| Covered | 320 | 37.81% | $184.51 | +$146.84 | 11.28% | $999.89 |
| LossHedge | 335 | 38.21% | $195.51 | +$141.30 | 10.35% | $1,000.31 |
| 01 · Strong M1 confirmation | 173 | 32.95% | $82.86 | −$60.46 | 9.64% | $984.91 |
| 02 · Completed M5 direction | 103 | 36.89% | $65.35 | −$23.36 | 7.84% | $996.95 |
| 03 · SMA25 and SMA50 alignment | 61 | 45.90% | $43.81 | +$58.94 | 3.02% | $1,013.40 |
| 04 · Limit cost relative to stop risk | 204 | 30.88% | $77.64 | −$100.54 | 23.49% | $951.60 |
| 05 · Require 2R after costs | 253 | 34.78% | $132.58 | +$108.30 | 12.96% | $1,002.73 |
| 06 · Allow 60 minutes, 3R cap | 320 | 35.63% | $184.33 | +$197.28 | 12.94% | $1,004.92 |
| 07 · Allow 60 minutes, 4R cap | 318 | 34.59% | $182.53 | +$228.29 | 13.98% | $992.13 |
| 08 · Test 07 plus cost limit | 203 | 28.57% | $78.79 | −$28.64 | 21.56% | $961.61 |
| 09 · Test 07 plus room for 2R net | 250 | 30.40% | $128.53 | +$176.10 | 16.20% | $978.97 |
| 10 · Test 08 plus M5 direction | 40 | 25.00% | $17.23 | −$40.42 | 9.49% | $986.34 |

**Entry accuracy.** Test 03 had the highest win rate, lowest full-period drawdown and strongest two-month median. Only 61 trades qualified. It missed the 100-trade minimum for the research comparison and lost money on the second price source.

**Larger swings.** The 60-minute limit added $50.43 versus Covered at the same 3R cap. Raising the cap to 4R added another $31.01. Test 07 held 53 positions longer than 30 minutes. Average winning trades rose from $9.24 to $11.42 versus Covered, while the win rate fell. Test 07 executed 179 buys and 139 sells, 1.38 trades per session and at most three simultaneous trades. It did not use the extra swing-hedge trigger.

**Trading costs.** Filtering out high-cost entries cut estimated costs by $106.87 in test 04, but removed profitable trades too. Test 07’s modeled $182.53 cost was about $0.57 per ticket. Its cheaper-spread scenario cut costs to $164.70 and increased net by only $1.18. New quotes change the accepted signals, size, exits and later decisions. Costs are already in the net return.

## Robustness checks for trial 07

| Modeled spread per ounce | Full-history net | Median two-month end | Best two-month end | Losing windows |
|---|---:|---:|---:|---:|
| $0.16, hypothetical | +$229.47 | $997.80 | $1,215.62 | 99 of 189 |
| $0.22, base | +$228.29 | $992.13 | $1,219.20 | 103 of 189 |
| $0.32, wider | +$99.43 | $975.02 | $1,185.20 | 112 of 189 |

The $0.24 spread gave +$164.99 and the previous-minute spread proxy gave +$199.56. Doubling fees and slippage at the base spread gave +$102.27. The proxy uses the previous minute’s recorded minimum plus $0.01. The current minute's minimum is unavailable at entry. Only the separate recorded-quote replay uses observed bid and ask ticks.

| Independent account restart | Trial 07 net |
|---|---:|
| February–June | −$72.30 |
| July–December 22 | +$323.55 |
| Earlier January history | +$33.84 |
| July–August broker at $0.22 | +$5.36 |
| July–August Twelve Data at $0.22 | −$144.14 |
| July–August broker at $0.37 | −$37.65 |
| July–August Twelve Data at $0.37 | −$76.88 |
| Eight recorded sessions, five trades | +$7.48 |
| Same quotes with one-second entry delay, three trades | −$5.98 |

The alternate price archive contains one-minute XAU/USD prices used as a bid proxy, with UTC+3 session labels and modeled spreads. Matched comparisons cover the same 44 dates. The January, early, late, tick and matched samples overlap with earlier research. These checks are not independent forward validation. **No trial passed the [predefined criteria](checks.csv).** The results support further testing only.

## Reproduction and limits

- The model uses one ounce per lot, 0.01 lot increments and 1:500 leverage. It budgets 0.50% of the lower of balance and equity at each entry. At most ten open positions, ten daily entries and three losing exits before blocking new trades. All individual stops remain in place. The base model charges $0.10 per ounce of slippage per side and $0.07 round-trip fees in addition to spread.
- A window starts on every available broker session with full coverage to its calendar anniversary, excluding the anniversary itself. At month end the date is clipped to the last valid day. Zero-trade days remain. Positions never carry overnight. With no partial or group exits in these trials, entry and exit conditions are independent of volume. Each restart resizes trades using then-current balance, equity and margin. The script rejects cases where a size or margin limit could change the trade sequence.
- The peak realized balance counts each ticket exit. As an additional check, crediting all trades in each day their entire gross target from that day's starting balance and ignoring all losses gave an upper bound below $1,274 in every window across all three spreads. This bound is deliberately optimistic. It rules out even a temporary doubling within the replay assumptions. Minute bars cannot show the exact order of intraminute prices. A stop wins ties.
- [252 direct replay checks](window-audit.csv) cover each best, worst and middle window at each spread. The full minute engine reproduced peak and ending balances. [Full comparisons](comparison.csv), [trades](trades.csv) and [monthly returns in dollars](months.csv) cover the continuous runs. Filter by test and scenario before aggregating.
- Run `scripts/research/m1_target.py`, then `scripts/research/m1_target_windows.py` and `scripts/research/render_m1_target.py` in the project research environment with pinned archives. The ZIP excludes the raw price histories. All performance figures come from Python simulations. Version 1.07 compiled for Strategy Tester only. The performance figures await native tick testing and independent forward validation.
