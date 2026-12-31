# Selecting U04 entries on recorded gold quotes

**All 1,300 accounts traded and lost money.** ESwitch matched E03Q’s net in every standard-cost replay and lost more in all 65 higher-cost replays. USwitch lost more than UE48 in all 130 comparisons.

Both benchmarks skip entries from noon to 15:00 broker time. E-variants retain the 4× gross limit of E03Q and U-variants retain UE48’s 4.8× limit. The [study plan](../PLAN.md) defines each selection rule. The first four numeric columns use standard costs. Each profitable count covers 64 variable timing schedules at the indicated cost.

| Model | Fixed trades | Fixed peak gross | Fixed net | Variable median | Profitable | Higher-cost fixed net | Higher-cost variable median | Profitable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 12 | 3.99x | -$19.30 | -$21.24 | 0/64 | -$9.29 | -$10.03 | 0/64 |
| EOnly | 6 | 3.99x | -$22.96 | -$22.95 | 0/64 | -$6.06 | -$6.07 | 0/64 |
| EFixed | 12 | 3.99x | -$19.30 | -$21.24 | 0/64 | -$9.99 | -$10.69 | 0/64 |
| ESwitch | 12 | 3.99x | -$19.30 | -$21.24 | 0/64 | -$25.70 | -$26.43 | 0/64 |
| ECap | 12 | 4.00x | -$8.68 | -$14.87 | 0/64 | -$12.17 | -$18.71 | 0/64 |
| UE48 | 12 | 4.78x | -$22.47 | -$24.66 | 0/64 | -$10.23 | -$10.68 | 0/64 |
| UOnly | 6 | 4.78x | -$24.49 | -$24.48 | 0/64 | -$2.92 | -$2.92 | 0/64 |
| UFixed | 12 | 4.78x | -$22.47 | -$24.66 | 0/64 | -$10.57 | -$10.94 | 0/64 |
| USwitch | 12 | 4.78x | -$23.21 | -$25.58 | 0/64 | -$26.47 | -$26.76 | 0/64 |
| UCap | 12 | 4.80x | -$10.39 | -$17.86 | 0/64 | -$14.78 | -$22.52 | 0/64 |

## What changed on the selected trades

At standard fixed timing ESwitch applied U04 rules to four shorts. All four stopped out for a combined $23.36 loss. The original E03Q trades had the same sizes and outcomes, leaving account net unchanged. USwitch enlarged three losing shorts. Including subsequent trades, it lost $0.74 more than UE48.

Higher costs made the sizing difference larger. On December 16 at 17:56 and December 21 at 10:28 and 16:17, ESwitch increased the three shorts from 0.27 lots each to 1.09–1.10 lots. USwitch increased them from 0.13 to 1.30–1.32 lots. ESwitch also opened a December 21 short at 18:44 that E03Q had rejected for insufficient movement relative to cost. That trade lost $2.81. With changes on retained trades included, losses grew by $16.41 for ESwitch and $16.24 for USwitch.

UOnly reduced losses relative to UE48 on 34 of 64 paired schedules at both costs. EOnly did so on 8 of 64. Each still lost money on every schedule. The two Cap variants improved net on most standard schedules and none at higher costs.

## Checks and limits

All 260 unchanged controls reproduced the earlier [midday omission study](../../m1-levelentry-mt5-2026-12-29/hours/quotes.csv). The audit checked 13,509 fills, gross exposure at submission, sizes, stops, and actual losses. The largest individual loss was 1.01% of the sizing basis. No planned limit overrun occurred in this replay.

The latest verified local XAUUSD-STDc archive covers 6,416,280 quotes over 15 sessions, December 4–24, 2026. Every schedule uses those prices. Timing changes cannot establish future profit probabilities. Fixed checks take 150 ms followed by 250 ms transit. Variable schedules pair 50–300 ms checks and 100–500 ms transit across all models. Both cost levels retain recorded spreads. Higher costs double standard slippage of $0.10 per fill and the $0.07 round-trip fee per ounce.

[Summary](summary.csv) · [Fixed runs](fixed.csv) · [Variable runs](delay.csv) · [Paired effects](matched.csv) · [Fixed trade comparisons](trade-effects.csv) · [Fixed trades](trades.csv) · [Decisions](decisions.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
