# Entry filters on recorded MT5 gold quotes

**None of the six entry filters produced a profitable replay.** Of 780 runs with the new filters, 455 lost money and 325 had no trades. At standard fixed timing, LE01 and LE02 rejected all 71 proposals. LE03 accepted one December 8 buy and lost $0.39.

Both variable columns report net USD across 64 paired schedules. The following counts show how many schedules made a profit and how many placed no trades at that cost. The first set of columns uses standard costs.

| Model | Fixed trades | Fixed net | Variable median | Profitable / inactive | Higher-cost fixed trades | Higher-cost fixed net | Higher-cost variable median | Profitable / inactive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 17 | -$16.28 | -$18.11 | 0 / 0 | 10 | -$12.43 | -$12.93 | 0 / 0 |
| U04 | 12 | +$50.91 | -$23.07 | 25 / 0 | 16 | -$127.84 | -$127.57 | 0 / 0 |
| UE48 | 17 | -$22.96 | -$24.91 | 0 / 0 | 10 | -$11.74 | -$12.03 | 0 / 0 |
| LE01 | 0 | $0.00 | $0.00 | 0 / 64 | 0 | $0.00 | $0.00 | 0 / 64 |
| LE02 | 0 | $0.00 | $0.00 | 0 / 64 | 0 | $0.00 | $0.00 | 0 / 64 |
| LE03 | 1 | -$0.39 | -$0.39 | 0 / 0 | 0 | $0.00 | $0.00 | 0 / 64 |
| LE04 | 13 | -$18.91 | -$18.87 | 0 / 0 | 8 | -$16.71 | -$16.72 | 0 / 0 |
| LE05 | 14 | -$20.17 | -$20.12 | 0 / 0 | 8 | -$16.71 | -$16.72 | 0 / 0 |
| LE06 | 14 | -$23.55 | -$23.47 | 0 / 0 | 8 | -$13.09 | -$13.13 | 0 / 0 |

## Which trades changed

At standard fixed timing, **LE05** kept 13 of E03Q’s 17 trades. It avoided two losses totaling $4.14 but missed $6.95 from the December 22 short at 17:53 and December 23 buy at 16:02. Both failed the session and price pattern checks. A new December 21 short at 14:32 lost $1.22, while retained trades gained $0.14 relative to E03Q. The final loss increased by $3.89 and drawdown rose from 2.65% to 2.93%.

**LE06** skipped the same four trades relative to UE48. It avoided $4.77 of losses and missed $4.20 of gains. The new short lost $0.59 and retained trades lost an additional $0.58. The final loss increased by $0.59 and drawdown rose from 2.68% to 3.16%. Each parent had blocked that extra short under its daily limit.

At higher fixed costs, both filters skipped only the two winning trades. LE05 trailed E03Q by $4.28 and LE06 trailed UE48 by $1.35. Across variable delays, LE05 earned more than E03Q on 2 of 64 schedules at standard costs and none at higher costs. LE06 beat UE48 on 40 at standard costs, 3 at higher costs and 3 at both. Every improvement still ended in a loss.

## Scope and checks

The [study plan](../PLAN.md) uses $1,000 accounts, modeled 1:500 leverage and P35 risk limits. Every schedule replayed the same 6,416,280 recorded XAUUSD-STDc quotes over 15 sessions from December 4 to 24, 2026. No newer verified project archive was available. These repeated prices can test timing sensitivity but cannot establish future profitability.

Fixed timing uses a 150 ms check and 250 ms transit. Variable schedules use 50–300 ms checks and 100–500 ms transit, paired by minute. Both tests retain observed spreads. Higher costs double the standard $0.10 adverse move per fill and $0.07 round-trip fee per ounce. All 390 benchmark accounts matched the original results exactly. The replay checked completed candles, filters, lots and stops, and reconciled 9,977 trades across 1,170 simulated accounts. Only U04 exceeded planned risk limits.

[Summary](summary.csv) · [Fixed runs](fixed.csv) · [Variable runs](delay.csv) · [Paired comparisons](matched.csv) · [Trade effects](trade-effects.csv) · [Fixed trades](trades.csv) · [Decisions](decisions.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
