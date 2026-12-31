# Exploratory follow-up on sideways markets

**Keep the original rules.** Excluding range entries made T01A profitable under the main December timing. The advantage disappeared under other timings, and the change cut full-period 2026 profit by $450.42.

We chose this hypothesis **after seeing** that both models lost on five of six range trades in the 15-session December replay. All tests reuse earlier data. These variants remain separate from the main study and its selection.

## Rules

- R1 and R2 remove signals that the existing model classifies as range, starting from T01A and U01B respectively.
- R3 and R4 keep those signals and halve their planned risk after the 6× gross exposure cap. Order volume rounds down to 0.01 lots.
- The range rule uses a completed 30-minute net move at most 15% of total absolute minute changes, after excluding extreme conditions from the range label. Every other rule stays fixed. Each independent run starts flat at $1,000 with modeled 1:500 leverage.

## Recorded quotes

Prices span December 4–24, 2026. The three fixed tests change the initial check while keeping transit at 250 ms. Variable schedules draw checks from 50–300 ms and transit from 100–500 ms using the same 64 schedules as the prior study. Figures are net USD. The final column counts schedules with both more profit and lower equity drawdown than the corresponding parent.

| Model | 50 ms | 150 ms | 300 ms | Variable median | Profitable | Improved both |
|---|---:|---:|---:|---:|---:|---:|
| T01A | −0.58 | −3.99 | −5.70 | −5.79 | 25/64 | — |
| R1 skip range | −22.62 | +14.18 | −4.51 | +4.54 | 44/64 | 5/64 |
| R3 half risk | −20.46 | +7.41 | −12.57 | +1.64 | 36/64 | 4/64 |
| U01B | −20.13 | −19.47 | −50.71 | −22.04 | 0/64 | — |
| R2 skip range | −24.78 | −2.34 | −31.97 | −8.86 | 0/64 | 35/64 |
| R4 half risk | −18.40 | −9.71 | −41.30 | −13.33 | 2/64 | 6/64 |

R1 made ten trades at the main timing, with 2.32% drawdown against T01A's 1.96%. The variable timing counts describe repeated tests of the same quotes. They cannot estimate future probabilities.

## Historical candles

The older sample covers 80 eligible sessions in 2025. The 231-session 2026 account runs February 2 through December 22. The early and July columns restart from $1,000 for February–June and July–December. The combined stress increases spread from $0.22 to $0.32 per ounce and doubles fees and slippage. Figures are net USD except maximum equity drawdown on the full standard-cost replay.

| Model | 2025 | Early | Full 2026 | Drawdown | July restart | Combined stress |
|---|---:|---:|---:|---:|---:|---:|
| T01A | +36.38 | +374.09 | +964.01 | 6.06% | +428.88 | +644.02 |
| R1 | −54.90 | +273.62 | +513.59 | 7.53% | +188.89 | +344.38 |
| R3 | +15.06 | +384.58 | +744.44 | 6.78% | +259.77 | +515.17 |
| U01B | +55.43 | +398.54 | +821.89 | 7.23% | +302.77 | +487.31 |
| R2 | −27.34 | +279.74 | +566.01 | 7.53% | +223.68 | +305.97 |
| R4 | +29.94 | +372.87 | +614.31 | 6.74% | +175.30 | +350.26 |

The original T01A range trades earned $278.71 on 67 fills in 2026. The equivalent U01B trades earned $231.58 on 78 fills. Blocking them changes later eligibility, daily pauses and sizes, so the full-account difference can exceed their original profit.

[Fixed runs](runs.csv) · [Trade ledger](trades.csv) · [Variable delays](delay.csv) · [Timing summary](summary.csv)

All 144 parent runs matched earlier archived results. To reproduce with local archives, run `scripts/research/m1_stability_range.py`. No broker connection or deployment.
