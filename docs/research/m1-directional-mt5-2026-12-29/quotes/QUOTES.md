# Separate buy and sell rules on recorded MT5 gold quotes

**Split lost money on every replay.** Its standard fixed run gained $2.37 on 28 buys and lost $16.78 on seven sells. The three trend buys made $3.88 and the 25 reversal buys lost $1.51. At higher fixed costs the 25 buys made $2.43 and five sells lost $3.89. Changes in modeled costs can change which proposals qualify.

All 2,600 account replays traded. There were 71 gains and 2,529 losses. No model was profitable at both costs on the same schedule. **Every gain disappeared after subtracting that replay’s best day.** This arithmetic check holds all other trades fixed.

- BuyOnly produced 59 gains at standard costs, including 58 of 64 variable schedules. Every one depended on December 23. Its standard fixed run made $3.67 that day and lost $1.66 across three December 24 buys. No BuyOnly replay profited at higher costs.
- The other 12 gains came from Trend and AddBuys at higher costs. All depended on December 4.
- Every active sell stream ended at a loss. SellEarly improved on E03Q’s net and drawdown in all 64 variable schedules at each cost. On standard fixed timing, the December 16 short at 17:56 went from a $5.61 loss to a $3.71 gain, accounting for $9.32 of the $9.69 improvement.

## Paired results

Fixed counts and side contributions use standard costs. Each median covers 64 variable schedules. Gain, loss and inactive counts classify those same schedules. Dollar amounts are rounded separately. BuyOnly and SellOnly are separate accounts, so later trade sizes and eligibility can differ from E03Q’s.

| Model | Fixed buys / sells | Buy net | Sell net | Fixed net | Variable median | Gains / losses / inactive | Higher-cost variable median | Gains / losses / inactive |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 4 / 8 | +$2.04 | -$21.34 | -$19.30 | -$21.24 | 0 / 64 / 0 | -$10.03 | 0 / 64 / 0 |
| EGuard | 4 / 8 | +$2.04 | -$21.34 | -$19.30 | -$21.24 | 0 / 64 / 0 | -$10.03 | 0 / 64 / 0 |
| BuyOnly | 4 / 0 | +$2.01 | $0.00 | +$2.01 | +$1.99 | 58 / 6 / 0 | -$4.49 | 0 / 64 / 0 |
| SellOnly | 0 / 8 | $0.00 | -$21.31 | -$21.31 | -$22.88 | 0 / 64 / 0 | -$5.48 | 0 / 64 / 0 |
| Reversal | 25 / 8 | -$10.15 | -$21.16 | -$31.30 | -$35.76 | 0 / 64 / 0 | -$13.88 | 0 / 64 / 0 |
| Retest | 1 / 8 | -$4.16 | -$21.15 | -$25.30 | -$26.94 | 0 / 64 / 0 | -$9.78 | 0 / 64 / 0 |
| Trend | 4 / 8 | -$1.46 | -$21.45 | -$22.90 | -$24.28 | 0 / 64 / 0 | -$1.10 | 10 / 54 / 0 |
| BuyMix | 26 / 8 | -$2.45 | -$21.31 | -$23.76 | -$28.33 | 0 / 64 / 0 | -$7.74 | 0 / 64 / 0 |
| AddBuys | 27 / 8 | +$2.68 | -$21.34 | -$18.66 | -$23.34 | 0 / 64 / 0 | -$4.39 | 2 / 62 / 0 |
| Bear | 4 / 7 | +$2.04 | -$22.43 | -$20.40 | -$22.36 | 0 / 64 / 0 | -$10.41 | 0 / 64 / 0 |
| EntryPair | 26 / 7 | -$2.45 | -$22.43 | -$24.89 | -$29.49 | 0 / 64 / 0 | -$8.12 | 0 / 64 / 0 |
| BuyEarly | 4 / 8 | +$2.04 | -$21.34 | -$19.30 | -$21.24 | 0 / 64 / 0 | -$10.03 | 0 / 64 / 0 |
| BuyLate | 4 / 8 | +$2.04 | -$21.34 | -$19.30 | -$21.24 | 0 / 64 / 0 | -$10.03 | 0 / 64 / 0 |
| SellEarly | 4 / 9 | +$2.01 | -$11.62 | -$9.61 | -$9.85 | 0 / 64 / 0 | -$7.50 | 0 / 64 / 0 |
| SellLate | 4 / 8 | +$2.04 | -$21.22 | -$19.18 | -$21.11 | 0 / 64 / 0 | -$10.00 | 0 / 64 / 0 |
| TrailPair | 4 / 8 | +$2.04 | -$21.22 | -$19.18 | -$21.11 | 0 / 64 / 0 | -$10.00 | 0 / 64 / 0 |
| BuyRisk | 4 / 8 | +$0.98 | -$21.31 | -$20.32 | -$22.28 | 0 / 64 / 0 | -$7.74 | 0 / 64 / 0 |
| SellRisk | 4 / 8 | +$2.04 | -$16.06 | -$14.02 | -$15.49 | 0 / 64 / 0 | -$8.72 | 0 / 64 / 0 |
| RiskPair | 4 / 8 | +$0.98 | -$16.06 | -$15.07 | -$16.55 | 0 / 64 / 0 | -$6.31 | 0 / 64 / 0 |
| Split | 28 / 7 | +$2.37 | -$16.78 | -$14.41 | -$18.26 | 0 / 64 / 0 | -$3.80 | 0 / 64 / 0 |

## Scope and checks

The [study plan](../PLAN.md) uses $1,000 accounts, modeled 1:500 leverage, and entries during 09:00–11:59 and 15:00–18:59 broker time. The latest verified local archive has 6,416,280 XAUUSD-STDc quotes from 15 sessions, December 4–24, 2026. No newer verified project capture was available. The schedules reuse these prices and provide no independent estimate of future success.

Fixed timing uses a 150 ms check followed by 250 ms transit. Variable checks of 50–300 ms and transit of 100–500 ms are paired by minute across all models. Observed spreads remain unchanged. Higher costs double the standard $0.10 slippage per fill and $0.07 round-trip fee per ounce.

The audit reproduced the 260 E03Q and EGuard controls and reconciled 41,724 trades. Checks covered side-specific limits, lots, entry and fill quotes, and each trailing update. The largest realized ticket loss was 0.84% of its sizing basis. There were no recorded risk overruns.

[Summary](summary.csv) · [Fixed runs](fixed.csv) · [Variable runs](delay.csv) · [Paired effects](matched.csv) · [Fixed trade comparisons](trade-effects.csv) · [Trades](trades.csv) · [Decisions](decisions.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
