# Gold M1 | Entry confirmation and trailing stops

**Keep the original entries and stops as the research baseline.** None of the 60 combinations improved every required measure. On the original entries, all five ways of tightening stops reduced profit across the full candle history. An additional test that trailed only selected positions produced a small gain, with little evidence of greater consistency.

[Explore the interactive comparison](index.html) · [Read the study plan](PLAN.md) · [See all results and failed checks](summary.csv)

## What changed

Every replay used the existing XAUUSD-STDc MT5 archive, $1,000 starting balance, 1:500 modeled leverage and the same trading costs. P11 clears the loss count each day. P12 carries at most one loss forward. Both carry the account balance forward. The 2% per-trade ceiling, daily profit pause and 3% planned combined and daily loss budgets stayed in place. Actual losses may exceed a planned stop.

The main study crossed five entry rules with six stop rules under each model. A buy or sell could use the original signal, wait for a continuation close, wait for a midpoint pullback, require an additional SELL breakout retest, or require a strong directional close. Stop rules included the unchanged stop, a move to cover costs, a series of profit locks, a volatility trail, a late trail and a three-candle swing trail. The [plan](PLAN.md) gives the exact thresholds.

## Entry results

The February–June screen selected **E4 with T4** for both models. E4 requires the signal candle body to be at least 0.4 times average true range and the close to be within the outer quarter of its range in the direction of the trade. T4 waits for a favorable move of 2R before following 1.5R behind price. R is the initial distance from the filled entry to the stop.

The early advantage reversed from July onward. All five-session starts below begin at $1,000. Positive counts include all 121 starts in the denominator. These starts overlap and reuse historical dates studied previously.

| Setup | Full candle net | Maximum equity drawdown | Profitable July–December starts | Median five-session net |
|---|---:|---:|---:|---:|
| P11 original | +$965.15 | 13.40% | 82 | +$23.24 |
| P11 strong close only | +$538.99 | 13.17% | 64 | +$4.62 |
| P11 strong close and late trail | +$631.42 | 12.89% | 67 | +$5.67 |
| P12 original | +$1,086.46 | 11.36% | 81 | +$19.80 |
| P12 strong close only | +$590.26 | 11.28% | 64 | +$2.63 |
| P12 strong close and late trail | +$638.85 | 11.00% | 67 | +$4.62 |

The SELL retest with fixed stops produced 86 profitable starts for P11 and 87 for P12. Median profits fell to $18.67 and $17.38, respectively. The continuation and midpoint entries also reduced full-period net. See [early selection](selection.csv), [later five-session results](late-starts.csv) and [continuous candle accounts](candles.csv).

## When did a trailing stop help?

Only 6 of 50 trailing combinations earned more over the full period than the fixed stop with exactly the same entry rule and sizing model. The table isolates stop changes on original entries across 231 sessions from February 2 to December 22, 2026.

| Stop rule | P11 net | P12 net | P12 stopped by tightened stop | P12 trades helped / hurt |
|---|---:|---:|---:|---:|
| Original | +$965.15 | +$1,086.46 | 0 | 0 / 0 |
| Move to cover costs at 1R | +$730.53 | +$816.38 | 51 | 32 / 19 |
| Step locks | +$713.80 | +$657.87 | 61 | 34 / 27 |
| Two ATR trail | +$685.36 | +$741.37 | 38 | 18 / 20 |
| Late trail | +$809.63 | +$943.65 | 18 | 10 / 8 |
| Three-candle swing | +$615.80 | +$536.54 | 61 | 26 / 35 |

Each affected ticket was repriced with the same side, quantity, entry, original stop, target and expiry. On P12, moving to cover costs at 1R rescued 32 losses, including exits near break-even. Ten of the 19 hurt trades would have reached the target. The direct effect was −$195.77. The full-account effect was −$270.08 because earlier exits also change later eligibility and sizing. These effects must not be added. [Ticket comparisons](stop-effects.csv) · [Stop totals](stop-summary.csv) · [Every candle stop update](moves.csv)

## Selective trailing after inspecting the results

We retained every original signal and used T4 only on trades whose original signal already met E4. This is one of eight exploratory follow-ups, evaluated separately from the main screen.

- P11 gained $18.10 in full-period net, ending with +$983.26 and 13.20% drawdown. Its profitable five-session count stayed at 82/121. In an 80-session 2025 check, the change reduced profit by $10.82.
- P12 gained $8.28, ending with +$1,094.74. Drawdown rose to 11.66% and its profitable five-session count fell to 80/121. With doubled fees and slippage it earned $595.35 versus $648.22 for the original. It gained $3.54 over the original in the older check.

Both selective cases earned exactly the original result on the main recorded-quote replay. [Conditional tests](conditional.csv) · [Earlier comparisons](earlier.csv)

## Recorded quotes and timing

The separate December 4–24 simulation uses 6,416,280 MT5 quotes over 15 sessions, some overlapping the candle test. Results cannot be added. A simulated 150 ms price check and 250 ms transmission set the main timing. Recheck adds 150 ms to refreshed requests. These are assumed timings.

| Setup | Main quote net | Fills | Recheck net | Doubled fees and slippage |
|---|---:|---:|---:|---:|
| P11 original | +$9.80 | 13 | −$72.34 | −$22.21 |
| P12 original | −$37.81 | 17 | −$48.61 | −$45.37 |
| P11 strong close and late trail | +$32.53 | 8 | −$46.06 | +$1.11 |
| P12 strong close and late trail | −$14.67 | 12 | −$38.90 | −$21.35 |
| P11 strong close and swing trail | +$64.63 | 8 | −$16.38 | +$1.77 |

The last row was the best quote result after reviewing all combinations. Just one trade exited via the tightened stop. On December 16, a short changed from a $21.11 loss to a $10.76 gain. The result was positive at all 16 standard timing pairs, which reused the same prices. The extra check erased the profit. This setup earned only $440.61 in the full candle test and lost $43.41 on the older 80-session check.

No main quote run reached the 20-fill research minimum. More independent observations are needed. [Quote runs and one-minute stop delay](ticks.csv) · [Quote trade ledger](tick-trades.csv) · [Day omission tests](omit-quote-day.csv)

## Implementation and verification

The custom rules evaluate at the first quote of a later minute and can only tighten a stop. Existing gap, target and time exits take priority. A separate stress postpones each stop update by a minute and rechecks clearance. This is an offline simulation. The [MT5 trading guide](https://www.metatrader5.com/en/terminal/help/trading/general_concept) explains how the platform manages its built-in trailing feature.

The base candle spread was $0.22 per ounce, with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Wider spread was $0.32. The stress doubled fees and slippage. The study verified 12,358 candle tickets and 8,284 stop updates, including 1,777 exits through tightened stops across repeated scenarios.

Reproduce with `scripts/research/m1_ratchet.py` in the existing Python environment and private archives. The fixed forward comparison, MT5 program and live account were left unchanged.
