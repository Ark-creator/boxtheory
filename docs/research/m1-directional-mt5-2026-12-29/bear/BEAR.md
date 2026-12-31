# Why Bear gained in history and lost on December quotes

**At standard costs, the shorts Bear rejected would have earned $2.84.** Its $42.90 historical advantage came mainly from ten other trades that only Bear took. The largest were an August 5 buy (+$18.61), a November 12 short (+$13.46) and an April 1 buy (+$10.76).

The table accounts for Bear minus E03Q in USD. Positive amounts favor Bear. The rejected column credits avoided losses and subtracts missed gains. The other omission passed Bear’s sell test but only E03Q traded it. Common trades had unchanged exit prices across all four comparisons.

| Sample and cost | E03Q net | Bear net | Rejected shorts | Other omission | Bear-only trades | Common size change | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| 231 sessions, standard | 289.88 | 332.78 | −2.84 | −0.41 | +42.22 | +3.92 | +42.90 |
| 231 sessions, higher | 228.51 | 279.97 | +17.62 | −0.41 | +29.70 | +4.54 | +51.45 |
| 15 quote sessions, standard | −19.30 | −20.40 | −0.50 | 0 | −0.63 | +0.03 | −1.09 |
| 15 quote sessions, higher | −9.29 | −9.67 | −0.38 | 0 | 0 | 0 | −0.38 |

## The result depended on a few dates

At standard costs, blocking 91 shorts avoided $68.35 in losses but missed $71.19 of gains. Across the full ledger, the three largest daily improvements on August 5, April 1 and November 12 totaled $44.89. Subtracting them leaves Bear $1.99 behind.

At higher costs, blocking 79 shorts saved a net $17.62. Five dates supplied $18.09 of that benefit. Subtracting them leaves a $0.47 disadvantage on the rejected shorts. At both costs, the direct effect of rejected trades turned negative after June, falling from +$14.43 to −$17.27 at standard costs and from +$19.47 to −$1.85 at higher costs.

## What changed on recorded quotes

At fixed timing Bear avoided a December 21 loss of $0.36 but missed a December 22 winner of $0.86. It also took a losing December 21 short at 18:44 that E03Q’s daily limit had blocked. A smaller December 23 position saved $0.03. At higher costs the only difference was the missed December 22 winner.

This diagnostic compares [historical trades](../trades.csv) and [fixed quote trades](../quotes/trades.csv) by entry minute and side, checking prices and brackets. Bear requires bearish M1 and M5 candles and at least one bearish M15 or M30 candle. Changed fills affect later eligibility and sizing. The ledger accounts for those changes without assigning each to a specific earlier rejection. Date subtraction holds later trades fixed. The overlapping samples have different starting accounts and execution assumptions. Dollar figures round independently.

[Exact totals](summary.csv) · [Trade effects](effects.csv) · [Daily effects](days.csv) · [Date concentration](concentration.csv) · [Quote decisions](../quotes/decisions.csv)
