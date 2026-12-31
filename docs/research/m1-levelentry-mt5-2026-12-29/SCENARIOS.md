# Entry filters across 42 simulated gold trading sessions

**No account reached $4,000 from $1,000.** U04 recorded the highest balance with all positions closed at $1,748.24 and the largest equity drawdown at 44.22%. No replay triggered a stop-out.

LE05 earned more than E03Q at both costs on 178 of 576 paths. The median paired change was −$1.90 under standard costs and −$0.43 under higher costs. LE06 beat UE48 at both costs on 172 paths, with median changes of −$0.14 and −$0.47. Both filters improved the count of paths with gains in each 21-session half, while reducing the count profitable over the full period.

| Strategy | Profitable at both costs | Both halves at both costs | Median net, standard | Median net, higher | Worst drawdown | Inactive paths¹ | Median days traded¹ |
|---|---:|---:|---:|---:|---:|---:|---:|
| E03Q | 264 | 72 | +$3.80 | +$4.54 | 9.24% | 0 / 0 | 25.5 / 18 |
| U04 | 190 | 65 | −$22.02 | −$43.77 | 44.22% | 0 / 0 | 27 / 24 |
| UE48 | 244 | 58 | +$2.52 | +$4.08 | 7.48% | 0 / 0 | 25.5 / 18 |
| LE01 | 202 | 36 | −$0.48 | $0.00 | 3.17% | 7 / 43 | 6 / 4 |
| LE02 | 276 | 119 | +$0.75 | +$0.71 | 3.34% | 3 / 11 | 10 / 8 |
| LE03 | 244 | 47 | $0.00 | $0.00 | 1.78% | 8 / 29 | 6 / 4 |
| LE04 | 251 | 86 | +$1.94 | +$1.82 | 8.67% | 0 / 3 | 19 / 11 |
| LE05 | 253 | 82 | +$1.54 | +$2.91 | 9.37% | 0 / 3 | 21 / 14 |
| LE06 | 239 | 71 | +$1.71 | +$2.58 | 7.15% | 0 / 3 | 21 / 14 |

¹ Standard / higher costs. Inactive paths had no trades and contribute zero to the net distribution. Each model faced the same 576 paths under both costs. A gain must exceed zero. Each account carried its balance into the second half. Worst drawdown covers both cost settings.

The failed-break filter LE02 had the most profitable paths, yet its median gain stayed below $1 across 42 sessions at either cost. LE02 beat E03Q at both costs on 195 paths. The diagnostic filters traded on relatively few days.

## Coverage and checks

- The 48 new sequences reuse 230 archived sessions. We sampled 32 sequences in five-session blocks trimmed to 42 sessions and 16 from pairs of nonoverlapping 21-session blocks from July onward. Each sequence underlies 12 price transformations including trends, reversals, jumps and volatility changes. Counts reflect these related scenarios and cannot establish future probabilities.
- All 576 price histories had unique fingerprints. The study excluded sequences and fingerprints from prior related runs, including UEadaptive. Moving only the pre-July hourly, four-hour and daily warmup timestamps forward 25 weeks preserved prices and weekdays. Every path had 600 eligible minutes on each of 42 days.
- The standard model used $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee per ounce. The higher-cost model used $0.32, $0.20 and $0.14 respectively. Costs can change which trades qualify, their sizes and later opportunities.
- Across the first draw of each design and all 12 transformations, 144 control replays matched the original models. Removing the final 21 sessions left first-half trades and ending balances unchanged in 432 checks.

[Price fingerprints and source days](prices.csv) · [10,368 replays](results.csv) · [Combined and grouped results](summary.csv)
