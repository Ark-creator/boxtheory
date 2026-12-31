# Selecting U04 trades over 42 simulated gold sessions

**None of the eight variants increased the count of paths profitable at both costs versus its parent.** ESwitch fell from 274 to 257 profitable paths and USwitch from 254 to 224. Both recorded deeper worst drawdowns. The largest balance with all positions closed was $1,364.88 for UCap, which also recorded the largest drawdown at 21.41%. No account reached $4,000 or triggered a stop-out.

## Results on the same 576 paths

Each account started with $1,000 and skipped new entries from 12:00 through 14:59 broker time. A profitable path gained money under both cost assumptions. The halves column requires a gain in each 21-session half at both costs, carrying the balance forward. Inactive paths had no trades, contributed zero net and stayed in the denominator. Paired columns show standard / higher costs.

| Model | Profitable | Both halves | Median net, USD | Worst equity drawdown | Inactive | Peak closed balance, USD |
|---|---:|---:|---:|---:|---:|---:|
| E03Q | 274 | 108 | +3.62 / +3.49 | 7.67% | 0 / 0 | 1,181.05 |
| UE48 | 254 | 105 | +5.20 / +2.45 | 9.03% | 0 / 0 | 1,187.92 |
| EOnly | 246 | 75 | +1.73 / −0.01 | 6.74% | 10 / 16 | 1,218.66 |
| UOnly | 254 | 79 | +5.49 / 0.00 | 7.96% | 10 / 16 | 1,217.69 |
| EFixed | 263 | 104 | +3.24 / +1.25 | 11.45% | 0 / 0 | 1,230.58 |
| UFixed | 234 | 98 | +3.37 / +0.62 | 8.11% | 0 / 0 | 1,242.89 |
| ESwitch | 257 | 108 | +3.69 / +0.18 | 10.11% | 0 / 0 | 1,263.87 |
| USwitch | 224 | 96 | −0.47 / −2.48 | 12.53% | 0 / 0 | 1,325.79 |
| ECap | 251 | 101 | +3.86 / −12.22 | 18.22% | 0 / 0 | 1,305.22 |
| UCap | 244 | 106 | +3.54 / −13.48 | 21.41% | 0 / 0 | 1,364.88 |

## Matched comparisons

We subtracted the parent result on each path before taking the median change. A higher net can mean a smaller loss. The last column requires both higher net and lower maximum equity drawdown under each cost assumption.

| Variant | Parent | Median change, USD | Higher net at both costs | Lower net at both costs | Higher net and lower drawdown at both |
|---|---|---:|---:|---:|---:|
| EOnly | E03Q | +1.91 / −0.48 | 240 | 223 | 191 |
| UOnly | UE48 | +2.48 / −0.98 | 218 | 208 | 166 |
| EFixed | E03Q | 0.00 / 0.00 | 180 | 182 | 60 |
| UFixed | UE48 | 0.00 / 0.00 | 150 | 196 | 52 |
| ESwitch | E03Q | −0.02 / −3.08 | 181 | 238 | 26 |
| USwitch | UE48 | −1.41 / −2.60 | 151 | 238 | 17 |
| ECap | E03Q | −2.84 / −17.17 | 199 | 287 | 2 |
| UCap | UE48 | −6.25 / −21.77 | 190 | 289 | 3 |

ESwitch made money at both costs in 32 of 48 alternating-volatility paths and 11 of 48 random-direction paths. USwitch achieved 29 and 8 respectively. Requiring trades under both cost assumptions reduces the last column to 186 for EOnly and 158 for UOnly.

## Scope and verification

- We sampled 32 new sequences of five-session blocks trimmed to 42 days and 16 new pairs of disjoint 21-session blocks from July onward. Each sequence supplied 12 related price transformations. The 48 sequences reused 229 archived trading days. The counts cannot establish probabilities for future markets.
- All 576 fingerprints were unique. We excluded earlier sequences and fingerprints including both level-entry batches. For longer blocks we shifted the pre-July H1, H4 and daily warmup timestamps forward 25 weeks while preserving prices and weekdays. Every replay had 600 eligible decision minutes on each of 42 days before blocking midday entries.
- Standard costs per ounce used $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee. Higher costs used $0.32, $0.20 and $0.14 respectively. Both settings reran trade selection and sizing.
- Across the first draw from each design under all 12 transformations, 96 replays matched the prior midday controls. Withholding the final 21 sessions left first-half trades and balances unchanged in 480 checks.

[Price histories and source dates](prices.csv) · [11,520 account replays](results.csv) · [Totals and results by condition](summary.csv)
