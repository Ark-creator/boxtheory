# Higher exposure on recorded MT5 gold quotes

**All 1,950 replays lost money.** Raising exposure increased drawdown in all 1,560 comparisons with the original models. None of the twelve changes improved net results at both cost levels on any timing schedule. Even the smallest loss was $9.77.

The latest local XAUUSD-STDc archive covers 6,416,280 quotes over fifteen sessions from December 4 to 24, 2026. Every replay uses that same market history. The 64 alternative schedules measure sensitivity to execution delays. They cannot establish how often the strategy will profit in future markets.

## Account results

The [study plan](../PLAN.md) keeps each model’s entry filters, quality adjustments, stops and exits. Each P35 account starts with $1,000 and modeled leverage of 1:500. Planned risk remains capped at 3.5% per ticket, 4% combined and 4% daily. Gross exposure at submission uses the smaller of balance and equity. The original, X48, X60 and X80 limits multiply each model’s sizing factor by 4, 4.8, 6 and 8 respectively. C48 uses the smaller of 8 times the factor and 4.8. It allows larger trades than X48 when the strategy has reduced size.

Main timing uses a 150 ms check and 250 ms transit. The variable schedules use checks of 50–300 ms and transit of 100–500 ms, paired by minute across all models and costs. Both cost levels use the recorded spreads. The higher-cost case doubles the standard $0.10 slippage per fill and $0.07 round-trip fee per ounce. Costs can change eligibility. For example, G15D4Q took 18 trades at main timing and 12 at higher costs.

Net amounts are US dollars. The gross multiple and peak-to-trough equity drawdown are for the standard main run. Lot medians can fall between two valid 0.01 lot increments.

| Model | Main median lots | Peak gross | Main net | Main drawdown | Variable median net | Higher-cost main net | Higher-cost variable median net |
|---|---:|---:|---:|---:|---:|---:|---:|
| G15D4Q | 0.27 | 3.99x | -15.07 | 2.65% | -17.12 | -12.78 | -13.29 |
| G15D4QX48 | 0.32 | 4.80x | -18.19 | 3.17% | -20.59 | -15.24 | -15.87 |
| G15D4QX60 | 0.4 | 5.99x | -22.75 | 3.95% | -25.58 | -18.72 | -19.42 |
| G15D4QX80 | 0.535 | 8.00x | -31.18 | 5.19% | -37.28 | -21.28 | -21.89 |
| G15D4QC48 | 0.54 | 4.79x | -14.91 | 3.35% | -18.73 | -17.56 | -18.13 |
| E03Q | 0.27 | 4.00x | -16.28 | 2.65% | -18.11 | -12.43 | -12.93 |
| E03QX48 | 0.32 | 4.79x | -19.46 | 3.17% | -21.83 | -14.79 | -15.40 |
| E03QX60 | 0.4 | 6.00x | -24.36 | 3.95% | -27.16 | -18.16 | -18.84 |
| E03QX80 | 0.53 | 7.98x | -33.24 | 5.18% | -38.46 | -23.17 | -23.52 |
| E03QC48 | 0.54 | 4.80x | -17.30 | 3.35% | -21.00 | -16.82 | -17.13 |
| E02 | 0.54 | 3.99x | -20.71 | 3.13% | -22.83 | -17.05 | -18.06 |
| E02X48 | 0.65 | 4.79x | -24.52 | 3.75% | -26.79 | -20.40 | -21.67 |
| E02X60 | 0.805 | 5.99x | -27.20 | 4.55% | -30.60 | -23.00 | -24.88 |
| E02X80 | 1.07 | 7.99x | -30.88 | 5.56% | -35.47 | -26.32 | -27.66 |
| E02C48 | 1.085 | 4.80x | -14.40 | 4.10% | -17.84 | -19.97 | -21.37 |

## What contributed to the differences

E02C48 reduced the standard main loss by $6.31. Larger sizes on 14 shared trades contributed $4.55. A pause at 18:17 on December 23 avoided a $1.76 short loss. Drawdown rose from 3.13% to 4.10%. E02C48 improved net in 52 of 64 ordinary delay tests. On the four schedules where both models took identical trades at standard costs, E02C48 lost more each time. At higher costs all 64 comparisons favored E02.

C48 beat X80 at both cost levels on 61 of 64 schedules in each family. Against X48, the corresponding counts were zero for G15D4Q and E03Q and 31 for E02. In all three families, X48 produced lower drawdown than C48 on every variable schedule at both costs.

The table counts schedules out of 64 against each model’s unsuffixed parent. “Same trades” requires the same entries, brackets and exits within each cost comparison, allowing different lots.

| Model | Higher net at standard costs | Higher net at higher costs | Higher net at both costs | Higher net and lower drawdown at both | Same trades at both costs |
|---|---:|---:|---:|---:|---:|
| G15D4QX48 | 0 | 0 | 0 | 0 | 64 |
| G15D4QX60 | 0 | 0 | 0 | 0 | 64 |
| G15D4QX80 | 0 | 0 | 0 | 0 | 43 |
| G15D4QC48 | 21 | 0 | 0 | 0 | 43 |
| E03QX48 | 0 | 0 | 0 | 0 | 64 |
| E03QX60 | 0 | 0 | 0 | 0 | 64 |
| E03QX80 | 0 | 0 | 0 | 0 | 43 |
| E03QC48 | 7 | 0 | 0 | 0 | 43 |
| E02X48 | 0 | 0 | 0 | 0 | 47 |
| E02X60 | 0 | 0 | 0 | 0 | 3 |
| E02X80 | 0 | 0 | 0 | 0 | 4 |
| E02C48 | 52 | 0 | 0 | 0 | 2 |

## Checks

All 390 original accounts reproduced the prior sizing study. The audit independently recalculated sizing and order limits, checked recorded quotes at submission and arrival, verified lots and trailing stops, and reconciled all 27,596 simulated trades. The largest realized ticket loss was 1.69%. Maximum risk at fill was 1.67% and the largest measured session loss was 1.72%. No risk limit overrun occurred in this sample. All 2,340 paired net differences reconciled to size changes and unmatched trades. Shared entries had identical exits.

[Main runs](fixed.csv) · [Variable delays](delay.csv) · [Summary](historical-summary.csv) · [Paired effects](effects.csv) · [Paired costs](both-costs.csv) · [All comparisons](matched.csv) · [Main trades](trades.csv) · [Decisions](decisions.csv) · [Changed exits](changed-exits.csv) · [Risk](risk.csv) · [Overruns](overruns.csv)
