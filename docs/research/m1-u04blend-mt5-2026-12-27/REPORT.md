# Can adaptive exits protect a gold scalper’s profit?

**J18 improved the 2026 candle replay relative to U04 with the same 4× exposure limit. The advantage was small and did not carry over to the recorded bid and ask prices. Keep J18 for offline or demo comparison only.**

[Interactive dashboard](index.html) · [J18 rules](EXITS.md) · [Recorded quotes](quotes/QUOTES.md) · [Gap tests](gaps/GAPS.md) · [Original study plan](PLAN.md)

The study used archived MT5 XAUUSD-STDc prices, $1,000 per simulated account and 1:500 leverage. No broker connection, account changes or live orders were made. All profits below are hypothetical and net of modeled costs. The historical period covers 231 eligible sessions from February 2 to December 22, 2026. The shorter quote replay covers December 4–24 and overlaps the candle data.

## What changed

J18 evaluates each proposed M1 trade using completed candles. It retains U04’s long and short signals, original sizing tiers, loss controls and same-direction additions. The total value of positions at submission cannot exceed four times the smaller of balance and equity. A $1,000 account can therefore open up to $4,000 of gross position value at that point, even with 1:500 leverage.

Every position starts with a protective stop, profit target and one-hour time limit. The new rule decides at entry whether to allow the stop to move. It recalculates the market condition at each new proposal. It cannot see future price paths or their scenario labels.

| Condition in priority order | How J18 recognizes it | Stop management | Historical trades | Net |
|---|---|---|---:|---:|
| Volatility shock | ATR14 exceeds 1.5× the preceding 60-minute reference, or the last true range reaches 2.4 ATR | Allow trailing | 32 | +$237.62 |
| Directional move | Net progress in the trade direction reaches 25% of the last 30 minutes’ total movement and the latest ten minutes agree | Keep the original stop | 59 | +$38.37 |
| Swing | A reversal or choppy range with ATR of at least 3.5× estimated trading cost | Allow trailing | 74 | +$275.05 |
| Mixed | Remaining signals | Allow trailing | 160 | +$70.90 |

For eligible trades, a gain of 1.75 times the initial stop distance enables a trailing stop. The stop must cover modeled exit costs, leave two ATRs of space and never move backward. J18 tightened 69 of 325 positions in 228 steps. The size limit reduced 317 orders. The median size was 1.31 lots under the one-ounce-per-lot assumption. The account never held more than two positions at once in this replay.

## How much profit did the protection cost?

The comparison uses a 3.5% **maximum planned** risk per trade with combined and daily budgets of 4%. Actual risk can be smaller. Skipped prices can produce losses beyond these budgets. The July column starts a new $1,000 account on July 1. The last column measures the worst immediate loss from an isolated 2% adverse gap applied to historical open positions.

| Strategy | 231-session net | Max equity drawdown | Higher-cost net | July restart | 15-session quote net | Worst 2% gap |
|---|---:|---:|---:|---:|---:|---:|
| U04 original | +$3,564.24 | 13.41% | +$2,171.52 | +$1,507.67 | +$50.91 | 108.50% |
| U04 with 4× limit | +$615.55 | 8.37% | +$361.65 | +$164.91 | −$9.62 | 8.11% |
| G15 | +$333.39 | 6.16% | +$237.43 | +$10.63 | −$34.05 | 8.09% |
| G15D4 | +$310.32 | 6.12% | +$243.20 | +$65.54 | −$12.06 | 8.06% |
| J12 adaptive entries and stops | +$319.63 | 6.98% | +$245.81 | +$14.24 | −$32.04 | 8.11% |
| J17 adaptive sizing | +$257.68 | 6.43% | +$200.30 | +$14.86 | −$8.96 | 8.09% |
| **J18 adaptive stops** | **+$621.94** | **7.03%** | **+$400.49** | **+$189.77** | **−$9.62** | **8.10%** |

Against capped U04, J18 added **$6.40** using unrounded balances and lowered drawdown by **1.34 percentage points**. Against original U04, J18 retained only 17.45% of the historical profit. The gross limit provided almost all the gap protection. The original U04 reached 54.25× exposure while held. Its 108.50% stress loss signals possible account exhaustion. Gap tests do not estimate a broker’s actual liquidation price or the probability of such an event.

J18 ended at $1,621.94. It averaged 1.41 trades per eligible session on 139 active days. The 105 buys contributed $117.33 and the 220 sells contributed $504.61. Ten of eleven calendar months showed gains, with September roughly flat at −$0.01. The short side provided 81% of net profit. A change in direction or volatility could change that result substantially.

[Main accounts](history.csv) · [Capped U04](removals.csv) · [J17 accounts](followup-history.csv) · [J18 accounts](exits-history.csv) · [J18 trades](exits-trades.csv) · [J18 gap audit](gaps/exits.csv)

## Where consistency failed

### Calendar sensitivity

Every 42-session period begins with $1,000 and no open positions. Windows advance by one session, so adjacent results share 41 sessions. Only two complete, non-overlapping windows fit between July and December. J18 was profitable in one of those two at either cost level.

| Period | Capped U04 positive | J18 positive | J18 median net | J18 positive at higher costs | Higher-cost median |
|---|---:|---:|---:|---:|---:|
| Aug–Dec 2025 | 1/39 | 2/39 | −$41.57 | 2/39 | −$57.61 |
| Feb–Jun 2026 | 65/65 | 65/65 | +$146.21 | 65/65 | +$103.33 |
| Jul–Dec 2026 | 66/84 | 71/84 | +$23.36 | 37/84 | −$9.01 |

In the last period, J18 earned more with lower drawdown than capped U04 in 42 of 84 base windows. The complete 80-session 2025 account lost $38.20. The difference between the years and the higher-cost losses weaken the historical case for J18.

[Rolling accounts](exits-windows.csv) · [Starting date comparison](exits-window-summary.csv) · [Original models](window-summary.csv)

### Recorded MT5 prices

The most recent verified archive contains 6,416,280 quote updates across 15 trading days. J18 lost **$9.62 in 17 trades** at the main timing of 150 ms for the quote check and 250 ms for transit. It tightened one position five times. No changed stop triggered an exit. J18 and capped U04 had exactly the same net, drawdown and trade count at all 65 timings. J18 lost money on every one of the 64 variable schedules, with a median loss of $9.92. The original U04’s $50.91 main gain also proved sensitive to timing. Its variable median was −$23.07.

J12 lost across all six fixed and 64 variable settings at all three ceilings. At 3.5%, disabling trades on any single date still left a loss in all 975 timing and date combinations. Each of 48 balanced sequences reused all 15 recorded days. J12 lost in every 21-session half at both timings. J17, like J18, was tested only on the original recorded sequence and variable timings. No version has fresh prospective evidence here.

[J18 timing tests](exits-quotes.csv) · [J18 main fills](exits-quote-trades.csv) · [J17 tests](followup-quotes.csv) · [J12 and earlier models](quotes/QUOTES.md)

### Simulated market conditions

J18 ran on a separate set of 192 simulated 42-session paths. The same 16 draws were each transformed into twelve scenarios. The candles combine blocks of past MT5 price changes with hypothetical direction, volatility and jump patterns. Scenarios carry equal weight. They share source data, so raw counts cannot be interpreted as the odds of making money. Both halves means positive net in the first 21 and last 21 sessions of a continuous account.

| Strategy | Positive / 192 | Both halves | Median net | Higher-cost median | Worst drawdown at base costs |
|---|---:|---:|---:|---:|---:|
| U04 with 4× limit | 89 | 56 | −$7.73 | −$15.48 | 18.22% |
| G15D4 | 94 | 41 | −$1.02 | −$1.28 | 8.35% |
| J12 | 89 | 53 | −$3.05 | −$1.47 | 10.07% |
| **J18** | **90** | **47** | **−$9.34** | **−$21.26** | **17.49%** |

J18’s median was positive at both cost levels in only **two of twelve conditions**, fast reversals and alternating volatility. The base median was +$46.33 for fast reversals, −$47.27 for a decline followed by a rally, −$45.39 for random direction and −$22.31 for quiet ranges. Higher costs left 73 of 192 runs profitable. The worst stressed drawdown reached **21.92%**. Four paths at each cost level included a single loss above 4% despite the 3.5% planned ceiling.

No J18 account doubled or quadrupled $1,000 in these 42-session tests. The largest J18 balance recorded with all positions closed across these simulated paths was $1,189.93. The tests do not support the $4,000 goal in one to two months.

[Results by condition](exits-summary.csv) · [Simulated accounts](exits-results.csv) · [Price fingerprints](exits-draws.csv)

## How the combination evolved

**J12 was the original selection.** The [selection rules](PLAN.md) used 80 eligible 2025 sessions, 106 February–June 2026 sessions and 192 paths constructed from pre-July 2026 movements. Twelve of 16 variants qualified. J12 and J16 tied on the ranking measures and the ID rule selected J12. Prior strategy work had already examined these archives. We treated the later replays as sensitivity checks.

J12 combines U04’s directional entries with G15’s two-candle confirmation for shocks and mixed signals, smaller G15D4-style swing positions on weak confirmation and reduced size during drawdowns. Buys check completed M5 and M15 candles. Sells check M5 and M30. Directional moves need no extra confirmation. J12 skips extreme volatility and insufficient movement relative to costs.

| 3.5% version | 768 paths positive | Both halves | Median net | Higher-cost median | Positive median at both costs | Longer blocks, median net |
|---|---:|---:|---:|---:|---:|---:|
| U04 | 361 | 167 | −$16.03 | −$36.55 | 4/12 | +$34.69 |
| G15 | 416 | 211 | +$5.49 | +$2.55 | 9/12 | −$3.28 |
| G15D4 | 403 | 207 | +$3.06 | +$5.15 | 5/12 | +$5.41 |
| J12 | 408 | 214 | +$4.55 | +$3.80 | 6/12 | −$0.59 |

The main study used 64 draws of five-session blocks across twelve conditions. A second study used 32 pairs of non-overlapping 21-session blocks drawn from July onward. Days may repeat between draws. J12 recorded positive medians at both costs in only 3 of 12 conditions on the longer blocks. Compared with capped U04, J12 improved both net and drawdown on 411 of 768 main paths at base costs and 491 at higher costs. In the July–December historical sample it earned money on just 28 of 84 rolling windows.

J12 passed **4 of 10** preselected criteria at each risk ceiling. It qualified in development, made money on the July restart and higher-cost candle history, and kept the 2% gap loss under 10%. It missed the original profit, G15 drawdown, all-market, two-half consistency and both recorded-price targets. The 2%, 3.5% and 4% ceilings earned $282.87, $319.63 and $296.93 historically, respectively.

**Why test exits separately?** We matched the same decision time, side, setup, initial price, stop and target against capped U04. For 175 shared entries we first applied J12 lots to the original exits and then allowed J12’s actual exits. Sizing reduced net by $100.73. Changed exits added $41.47. The 146 entries seen only in capped U04 earned $204.91, while the 70 entries unique to J12 lost $31.74. Entry differences therefore cost $236.66. Later signals and available budgets depend on earlier trades, so these are accounting differences without a claim of isolated causality.

Removing all J12 trailing cut historical profit to $183.11 with 10.43% drawdown. Trailing every trade gave $279.55 with 6.85% drawdown. Removing the swing exception gave $291.31 with 6.77% drawdown.

**J17 and J18 were exploratory.** J17 kept the U04 signals, adjusted size and trailed only swings and shocks. It finished positive in 76 of its own 192 simulated paths, with a −$10.01 median. J12 earned money in 91 on that same set. J17’s changes to position size cost $252.00 on shared historical trades. The subsequent J18 experiment kept the original capped size and allowed only adaptive exits. The historical advantage needs testing on unseen data. Neither follow-up replaced J12 in the original comparison.

[Selection](selection.csv) · [Checks](checks.csv) · [Main paths](summary.csv) · [Market coverage](breadth.csv) · [Longer blocks](long-summary.csv) · [Capped comparison](paired-cap.csv) · [Rule changes](diagnostic-summary.csv) · [Matched entries](matched-entries.csv) · [Profit changes](profit-change.csv) · [J17 plan](FOLLOWUP.md) · [J17 results](followup-summary.csv)

## Limits and next decision

Keep J18 and capped U04 fixed for the next chronological XAUUSD-STDc demo capture. Include G15D4 as a lower-drawdown comparison. Record the broker’s actual bid, ask, volume specification, charges and order timing. Compare net profit, maximum equity drawdown, loss concentration and both 21-session halves without adjusting parameters during the sample. A new 42-session sample would be a first check. The current evidence does not justify trading real funds.

The custom Python replay assumes one ounce per lot and 0.01-lot increments. Standard candle costs use $0.22 spread, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Higher costs use $0.32, $0.20 and $0.14. Both recalculate the trades. Recorded quotes provide the observed bid and ask. Candle extrema can only approximate execution within each minute. [MetaTrader’s testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains tick data and delays. Drawdown tracks the percentage decline in equity from a prior peak, consistent with the [equity drawdown definition](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report).

### Reproduction in the project

All 415 M1 research tests passed. Separate checks reconciled account balances, entry sizes, stop changes, quote timings, draw fingerprints and trade totals. The results package includes the dashboard and tables. It excludes private source archives and trading executables.

Use the archived project data and scripts under `scripts/research/` with the prefix `m1_u04blend_`. The core strategy is in `m1_u04blend.py`.

1. Run `fit.py`, then `history.py history` and `history.py windows`.
2. Run `markets.py`, `long.py`, `gaps.py`, `quotes.py`, `quotes.py --omit` and `diagnostic_quotes.py`.
3. Run `followup.py`, `followup_gaps.py` and `matched.py`. Run `followup.py --exits`, `followup_gaps.py --exits` and `calendar.py` for J18.
4. Run `analysis.py`, `verify.py` and `view.py`. Open `index.html` locally and select **MT5 history · J17 and J18** for the two exploratory comparisons.
