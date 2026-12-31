# F120 and A120 switching on recorded gold quotes

**M12 and M48 lost money in every replay.** At standard costs, M48 reduced both loss and drawdown relative to both parent strategies in 43 of 64 variable schedules. Its median loss was $19.10. The simpler J18 lost a median $9.92.

The latest verified local XAUUSD-STDc export ends December 24, 2026 at 20:44:59.931 broker time. This offline study used 6,416,280 archived bid and ask quotes from 15 sessions beginning December 4. The schedules replay the same price history. They measure sensitivity to timing and cannot establish the probability of future profits.

## Results on $1,000

All accounts used P35 and modeled 1:500 leverage. Planned risk was limited to 3.5% per ticket and 4% across open trades and per day. The [study plan](../PLAN.md) defines the rules. M12 and M48 switch between adaptive sizing and larger swing positions. Their gross position limits are 12× and 4.8× the smaller of balance and equity at submission.

Main timing allowed a 150 ms check and 250 ms transit. Each of the 64 variable schedules paired the same 50–300 ms checks and 100–500 ms transit delays by minute across all models. Both cost levels used the recorded spreads. Higher costs doubled standard slippage of $0.10 per fill and a $0.07 round-trip fee per ounce. Net figures are US dollars. Drawdown measures the decline from peak equity.

| Cost | Model | Main trades | Main net | Main drawdown | Variable positive / 64 | Variable median net | Worst variable drawdown |
|---|---|---:|---:|---:|---:|---:|---:|
| Standard | F120 | 14 | -21.77 | 6.81% | 20 | -22.21 | 9.62% |
| Standard | A120 | 18 | -45.56 | 7.48% | 0 | -52.10 | 7.67% |
| Standard | J18 | 17 | -9.62 | 3.50% | 0 | -9.92 | 3.96% |
| Standard | M12 | 19 | -49.36 | 8.19% | 0 | -49.70 | 8.33% |
| Standard | M48 | 19 | -18.04 | 3.89% | 0 | -19.10 | 4.27% |
| Standard | D1 | 15 | -33.61 | 5.82% | 0 | -41.37 | 7.12% |
| Standard | D2 | 19 | -49.36 | 8.19% | 0 | -49.70 | 8.33% |
| Standard | D3 | 19 | -49.93 | 8.19% | 0 | -50.39 | 8.38% |
| Higher | F120 | 17 | -55.56 | 9.50% | 0 | -58.72 | 12.96% |
| Higher | A120 | 18 | -22.27 | 3.71% | 0 | -22.73 | 4.11% |
| Higher | J18 | 17 | -14.62 | 3.70% | 0 | -17.16 | 4.87% |
| Higher | M12 | 19 | -22.94 | 3.70% | 0 | -25.76 | 5.02% |
| Higher | M48 | 19 | -23.15 | 3.70% | 0 | -26.05 | 5.02% |
| Higher | D1 | 18 | -22.70 | 3.41% | 0 | -23.10 | 4.14% |
| Higher | D2 | 19 | -22.94 | 3.70% | 0 | -25.76 | 5.02% |
| Higher | D3 | 19 | -22.94 | 3.70% | 0 | -25.76 | 5.02% |

## Comparison with the parent strategies

Each row compares 64 paired variable schedules. The last column requires higher net and lower drawdown than both F120 and A120 on the same schedule.

| Cost | Model | Higher net than F120 | Higher net than A120 | Higher net than both | Both with lower drawdown |
|---|---|---:|---:|---:|---:|
| Standard | M12 | 3 | 36 | 3 | 0 |
| Standard | M48 | 43 | 64 | 43 | 43 |
| Higher | M12 | 57 | 0 | 0 | 0 |
| Higher | M48 | 57 | 0 | 0 | 0 |

## What changed

- **Swing sizing.** M12 had no fills using the swing rule. M48 recorded one such fill in every standard-cost replay. Each was the December 22 sell at 11:18, which earned $4.15 at main timing. Neither model filled a swing order under higher costs. D2, which applies A120 sizing to swings, therefore matched M12.
- **Added breakouts.** Aggregate net from the added entries was negative for both models in every timing and cost combination. At main timing and standard costs, M12 gained $2.93 on the December 14 sell and lost $13.20 on the December 21 sell. Across variable schedules, the median breakout contribution was −$10.33 for M12 and −$3.03 for M48. With higher costs these figures were −$7.40 and −$7.67.
- **Removing breakouts.** D1 improved M12’s net in 53 of 64 variable schedules at standard costs and 63 of 64 at higher costs. It still lost money every time. Its account-level difference includes later changes in position size and trade eligibility.
- **Trailing stops.** D3 restores J18’s trailing policy. At standard costs the new stops improved M12’s net relative to D3 by a median $0.57 on paired schedules. The change had no effect on net under higher costs.

## Checks

The final engine removed inherited high-risk flags from all added breakout times. Seven of 23 additional proposals in the replay period had such flags before the correction. None retained one. We verified all 1,040 accounts and 2,470 paired comparisons. All 390 archived controls matched. Checks covered sizing, routes, order times, bid and ask prices, trailing stops and balances. The largest single loss was 1.98% and the largest cumulative closed loss within one session was 3.38%. No fill or closed trade breached the account risk ceilings in this sample.

[Main runs](fixed.csv) · [Timing runs](delay.csv) · [Summary](historical-summary.csv) · [Comparisons](matched.csv) · [Routes](routes.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
