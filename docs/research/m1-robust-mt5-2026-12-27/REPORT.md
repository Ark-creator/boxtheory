# Gold M1 | Which W6 rules improved results across markets?

**Keep S06, P12 and W6 as benchmarks. None of the alternatives passed the [predefined checks](PLAN.md).** B16 improved on W6 in 2025 and under varying execution delays, but its median simulated balance and December quote profit were negative relative to starting capital. B02 and B18 led on 2026 candles. Their weaker results on other samples leave them suitable only for further research.

[Interactive rule explorer](index.html) · [2025 trade diagnosis](diagnosis/FINDINGS.md) · [Execution timing](quotes/QUOTES.md)

## Why the comparison matters

S06 provides the underlying buy and sell entries, stops, targets and loss-based position sizing. P12 carries at most one consecutive loss across sessions. W6 adds five changes to S06. Each simulated XAUUSD-STDc account starts at $1,000 with 1:500 modeled leverage, at most 2% planned risk per order, 3% combined and daily entry budgets and the daily pause once flat after at least a 1% gain.

We replayed all 32 on/off combinations of the five changes, plus P12. For each change we compared the 16 pairs differing only in that change. Full accounts were replayed each time so later trade eligibility and sizes could change. [All paired effects](effects.csv)

| Change enabled | Pairs earning more in 2025 | Pairs earning more in 2026 | Median 2026 net change |
|---|---:|---:|---:|
| Exclude extreme moves | 0/16 | 4/16 | −$56.99 |
| Add EMA25 trend pullbacks | 0/16 | 16/16 | +$328.55 |
| Reduce size at higher volatility | 3/16 | 3/16 | −$109.74 |
| Take half off at 1.5 times initial stop distance | 0/16 | 0/16 | −$276.75 |
| Tighten order checks | 6/16 | 8/16 | +$3.86 |

**The pullback signal reversed between samples.** It helped in every pair in 2026 and hurt in every pair in 2025. Partial exits reduced 2026 drawdown by a median 0.55 percentage points but always earned less in that full sample. These effects interact and should not be added.

## How the candidates were chosen

The initial screen used the 80 eligible 2025 sessions and February–June 2026, each at base and doubled fees and slippage. Eleven of the 30 alternative masks qualified. B16 had the strongest worst-period net per session among those alternatives. S06 and P12 both scored higher than B16. [Selection data](selection.csv) · [Development results](development.csv)

B16 is the previous V5 filter. It limits spread to the smaller of $0.40 or 18% of ATR14 and bid displacement to 15% of ATR14. On quotes it also halves the allowable price change for one order refresh. After inspecting full-period results, we separately checked B02, which adds only W6’s EMA25 trend pullbacks to S06, and B18, which adds the same pullbacks and B16's filter. The extra checks do not change the original selection.

| Model | 2025 net | 2026 net | 2026 max equity drawdown | July restart net | December quote net |
|---|---:|---:|---:|---:|---:|
| S06 | +$158.50 | +$1,038.45 | 13.55% | +$428.78 | −$46.82 |
| P12 | +$159.43 | +$1,086.46 | 11.36% | +$542.42 | −$37.81 |
| W6 | −$41.43 | +$876.18 | 7.93% | +$430.08 | −$36.02 |
| B16 | +$94.08 | +$970.50 | 13.11% | +$404.02 | −$28.37 |
| B02 | +$92.24 | +$1,553.81 | 8.80% | +$658.52 | −$46.82 |
| B18 | +$36.99 | +$1,498.80 | 8.79% | +$636.15 | −$28.37 |

The older sample uses August 25–December 31, 2025 with damaged sessions and two subsequent sessions excluded. The 2026 sample has 231 sessions from February 2 to December 22. The separate December 4–24 quote sample overlaps this period. These results cannot be added. Replaying without each model’s best three days left all six negative in 2025. B02 earned $1,061.56 without its best three days in 2026. [Candles](candles.csv) · [Concentration checks](concentration.csv)

## The $4,000 goal

**No one- or two-month test even reached $2,000 in realized balance.** The best historical two-month finish was $1,407.77 for B18. The best finish on any generated market was $1,579.90 for P12.

| Model | Profitable one-month starts | Profitable two-month starts | Two-month median balance | Higher-cost two-month wins | Older 42-session wins |
|---|---:|---:|---:|---:|---:|
| S06 | 180/210 | 179/189 | $1,114.72 | 140/189 | 37/39 |
| P12 | 177/210 | 173/189 | $1,126.92 | 161/189 | 36/39 |
| W6 | 193/210 | 189/189 | $1,137.38 | 169/189 | 9/39 |
| B16 | 173/210 | 171/189 | $1,105.21 | 118/189 | 34/39 |
| B02 | 209/210 | 189/189 | $1,205.29 | 186/189 | 23/39 |
| B18 | 207/210 | 189/189 | $1,199.93 | 173/189 | 14/39 |

Calendar starts overlap. Only five consecutive nonoverlapping two-month windows fit. B02 won all five, with finishes from $1,046.58 to $1,316.80. The older comparison counts eligible sessions and can span a longer calendar period. [Calendar totals](windows-summary.csv) · [B02 and B18](additional-windows-summary.csv) · [Disjoint starts](disjoint.csv) · [Higher costs and matched differences](calendar-check.csv)

## Price and execution stress

| Model | Profitable 42-session markets | Median balance | Worst equity drawdown | Profitable quote timings | Median quote net |
|---|---:|---:|---:|---:|---:|
| S06 | 84/256 | $950.39 | 28.67% | 10/64 | −$46.90 |
| P12 | 85/256 | $947.99 | 29.40% | 13/64 | −$37.57 |
| W6 | 90/256 | $966.17 | 21.90% | 5/64 | −$37.67 |
| B16 | 95/256 | $975.09 | 25.97% | 17/64 | −$23.15 |
| B02 | 84/256 | $951.89 | 28.74% | 2/64 | −$51.10 |
| B18 | 103/256 | $976.55 | 26.32% | 8/64 | −$28.32 |

The 256 markets use 32 new draws of historical gold blocks, each transformed into eight related price paths. The scenarios cover mixed markets, up and down drift, reversal, quiet range, whipsaw, sudden shocks and randomized direction. The mix is artificial. The counts do not estimate future odds. [Market results](scenarios-summary.csv) · [B02 and B18](additional-scenarios-summary.csv)

The base assumptions are $0.22 spread per ounce, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. The higher-cost calendar and synthetic replays combine a $0.32 spread with doubled fees and slippage. Continuous candle history tests these changes separately. In a deliberately extreme higher-cost shock, B02 risked $17.80 on a short and lost $350.93 when price jumped past the stop. Drawdown reached 46.84% on that path. Planned risk cannot cap gap losses.

All 33 models lost money on the original 15 quote days at all six fixed settings. The timing column above uses 64 common randomized schedules on those same days. B16 beat W6 across all 64 but lost money in 47. Repeated quotes provide no independent market evidence. See [timing estimates](quotes/summary.csv), [additional timings](quotes/additional-summary.csv) and the [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing).

## Reproduction

Use the existing project Python environment, archived MT5 data and scripts under `scripts/research`. All results are hypothetical. No terminal, program or live account was changed.

1. Run `m1_robust_history.py select`, then `m1_robust_history.py score`.
2. Run `m1_robust_paths.py windows` and `m1_robust_paths.py scenarios`. Repeat each with `--follow` for B02 and B18.
3. Run `m1_robust_quotes.py` and rerun with `--part follow`. Then run `m1_robust_diagnosis.py`, `m1_robust_checks.py` and `m1_robust_view.py`.
