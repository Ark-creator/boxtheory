# Gold M1 | What improved short-term consistency?

**Keep S06 and P12 as comparison strategies. W6 merits a separate demo test.** W6 had the lowest 2026 drawdown of these four and made money in every overlapping two-month start that year. It lost on the separate 2025 sample and the December quote replay. None of the changes met the [research criteria](PLAN.md). No tested one- or two-month account reached $2,000 or the $4,000 target.

[Interactive comparison](index.html) · [Detailed quote results](quotes/QUOTES.md) · [Verification results](verification-summary.csv)

## What we tested

Each simulated XAUUSD-STDc account started at $1,000 with modeled 1:500 leverage, a 2% maximum planned risk per order, 3% combined and daily entry budgets, protective stops, targets and a 60-minute expiry. Gaps can exceed these budgets. Both original strategies pause new entries once flat after a daily gain of at least 1%. S06 carries consecutive losses across sessions. P12 carries at most one.

| Model | Change | Trades | Net on 2026 candles | Max equity drawdown | December quote net |
|---|---|---:|---:|---:|---:|
| S06 | Original | 264 | +$1,038.45 | 13.55% | −$46.82 |
| P12 | Original | 260 | +$1,086.46 | 11.36% | −$37.81 |
| V1 | Skip extreme volatility | 266 | +$894.93 | 13.54% | −$46.82 |
| V2 | Change entries by market condition, including V1 | 452 | −$152.23 | 31.88% | −$38.69 |
| V3 | Reduce size in high volatility | 282 | +$725.37 | 14.22% | −$49.92 |
| V4 | Take half off at 1.5 times initial stop distance | 264 | +$686.91 | 13.09% | −$58.41 |
| V5 | Reject wide spreads and rapid quote changes | 271 | +$970.50 | 13.11% | −$28.37 |
| V6 | Combine on S06 | 460 | −$279.19 | 33.84% | −$7.64 |
| V7 | Combine on P12 | 450 | −$270.17 | 33.35% | −$6.40 |
| W6 | Restore S06 range entries in V6 | 285 | +$876.18 | 7.93% | −$36.02 |
| W7 | Restore P12 range entries in V7 | 278 | +$838.54 | 8.61% | −$28.24 |

The candles cover 231 sessions from February 2 through December 22, 2026. The 15 recorded quote sessions span December 4–24. They overlap and cannot be added. Trade counts refer to candles. V1 through V5 start from S06. The P12E3 quote reference halves the allowed price change for a refreshed P12 order. It lost $18.91 in December. [Candle runs](candles.csv) · [Quote runs](quotes/controls.csv) · [W6 and W7](restored.csv)

## Why we restored the original range entries

V7 tried to trade reversals after a temporary break of the prior 30-minute high or low. Those 240 trades lost $387.17. The other 210 trades together made $117.00. Changing entries affects subsequent position sizes and trading pauses, so removing those trades from the total would misstate the result. We replayed the accounts from scratch.

W6 and W7 retain the extreme-move filter, new EMA25 trend pullbacks, volatility sizing, partial exits and execution checks. They restore the original entries in sideways markets. **These follow-ups were designed after seeing the results.** Their performance needs independent validation.

V4 took 75 partial exits. Compared with holding the same quantity until each actual final exit, 22 helped and 53 hurt. That direct difference was −$194.30. The full-account difference versus S06 was −$351.54 including later sizing and entry changes. The two amounts must not be added. [Entry breakdown](by-entry.csv) · [Trade ledger](trades.csv) · [Follow-up ledger](restored-trades.csv)

## Did the improvement hold?

| Test | S06 | P12 | W6 | W7 |
|---|---:|---:|---:|---:|
| Profitable one-month starts | 180/210 | 177/210 | 193/210 | 186/210 |
| Profitable two-month starts | 179/189 | 173/189 | 189/189 | 187/189 |
| Median two-month balance | $1,114.72 | $1,126.92 | $1,137.38 | $1,138.73 |
| Profitable two-month starts at higher costs | 140/189 | 161/189 | 169/189 | 167/189 |
| Profitable 42-session starts in 2025 | 37/39 | 36/39 | 9/39 | 9/39 |
| Profitable 42-session synthetic markets | 85/256 | 86/256 | 96/256 | 90/256 |
| Median synthetic balance | $967.59 | $960.33 | $982.86 | $982.67 |
| Worst synthetic equity drawdown | 26.84% | 28.23% | 26.99% | 26.38% |

Only five nonoverlapping two-month examples fit in the 2026 archive. S06, W6 and W7 each won all five. W6’s weakest overlapping gain was $0.75. It beat S06 on 100 of 189 matched starts. Its 80-session 2025 net was −$41.43 versus S06’s +$158.50. The older check uses eligible sessions after excluding damaged dates and the two sessions following each, so elapsed calendar time varies.

Base spread was $0.22 per ounce, adverse fill $0.10 per side and round-trip fee $0.07 per ounce. Higher-cost calendar and synthetic tests use $0.32 spread and twice the fees and slippage. The continuous candle table's individual stress and wide runs vary those assumptions separately. [Calendar starts](windows.csv) · [Restored starts](restored-windows.csv) · [Disjoint examples](disjoint.csv) · [Stress and older starts](verification.csv)

## Simulated gold markets and execution

We rebuilt signals on 32 fresh block samples across eight market conditions, with paired prices for each account. The designs cover mixed prices, upward and downward drift, reversals, quiet ranges, whipsaws, shocks and random direction. The best two-month finish across the main synthetic tests was $1,424.59 for S06. W6 finished positive on 19/32 mixed samples and 7/32 quiet ones. The deliberately chosen mix cannot estimate future probabilities. [Scenario totals](scenarios-summary.csv) · [Follow-up totals](restored-scenarios-summary.csv)

On 16 additional resampled quote paths, W6 and W7 each finished ahead on 11/16 two-month runs at a 150 ms price check and 250 ms transit. Each won just 1/16 with a 50 ms check. Both lost on the original December sequence at all six settings. The replays reuse only 15 actual quote days. Partial exits assume immediate execution at the first eligible later minute with modeled slippage. Real execution delays can change fills, as the [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains. [Follow-up quote results](restored-quote-summary.csv)

## Reproduction and checks

Use the existing Python environment and private archives. Run the scripts in `scripts/research` with prefix `m1_climate_` in this order.

1. Run `history.py`, `paths.py windows`, `paths.py scenarios` and `quotes.py`.
2. Run `restore.py controls`, `restore.py synthetic`, `follow.py candles`, `follow.py quotes`, `verify.py` and `view.py`.

Original benchmarks matched prior ledgers on all 798 historical calendar restarts. The shared offline exit check now includes partial proceeds. The comparison checked the cash flows of 3,990 archived candle and quote trades across variants. The fixed MT5 program and live account were untouched. All results are hypothetical. No fresh broker data was added.
