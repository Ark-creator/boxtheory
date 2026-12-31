# Gold over 42 simulated trading sessions

**No account reached $4,000 from $1,000.** The highest balance with all positions closed was $1,842.29 for U04. Its worst equity drawdown across the scenarios was 45.85%.

Each row covers the same 576 price paths under two cost assumptions. A path counts as profitable at both costs only if the ending balance exceeded $1,000 in both replays. The next column also requires a gain in each consecutive 21-session half under both costs. The second half starts with the first half’s ending balance.

| Strategy | Profitable at both costs | Both halves at both costs | Median net, standard | Median net, higher costs | Worst equity drawdown |
|---|---:|---:|---:|---:|---:|
| E03Q | 230 | 94 | −$0.13 | +$2.22 | 7.57% |
| U04 | 196 | 85 | −$9.48 | −$47.91 | 45.85% |
| UEdef | 214 | 70 | −$1.11 | +$1.32 | 6.88% |
| UE48 | 202 | 67 | −$1.94 | +$1.30 | 8.44% |
| UE80 | 184 | 46 | −$4.69 | +$0.93 | 10.80% |

Enabling the more aggressive trades reduced the number of profitable paths. UE48 earned more than UEdef at both costs on 126 paths. UE80 did so on 127. The median paired change in standard-cost profit was −$1.44 for UE48 and −$2.33 for UE80. These comparisons include the effect of earlier fills on later position size and eligibility.

## What the samples represent

- We drew 32 sequences in five-session blocks, trimming the final block to reach 42 sessions. Separately, 16 sequences each used two nonoverlapping 21-session blocks from July onward. The 12 price transformations of each sequence include trends, reversals, sideways markets, volatility shifts and jumps. The combined counts weight the first design twice as heavily because it has twice as many draws.
- The 48 sequences reuse 230 distinct archived sessions. The conditions are related, and the results cannot establish probabilities for future markets. Each synthetic price history had a distinct fingerprint. We excluded source sequences used by the previous exposure and related studies.
- For the longer blocks we used only pre-July H1, H4 and daily bars to initialize indicators. We moved their timestamps forward exactly 25 weeks, preserving weekdays and price values. This made a completed daily bar available before the first simulated session. All 192 long-block price fingerprints matched a reconstruction without moving any source prices. All paths had 600 eligible decision minutes on each of 42 sessions.
- Each cost assumption reruns entry selection and sizing. A higher spread can remove trades and change later results. Standard costs per ounce were $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee. Higher costs were $0.32, $0.20 and $0.14 respectively.

Across the first draw in each design and all 12 transformations, 96 benchmark replays matched the original strategies. In 240 replays, removing the final 21 sessions left first-half fills and ending balances unchanged. No simulated account hit the stop-out rule.

[Source sequences and price fingerprints](prices.csv) · [Individual replays](results.csv) · [Grouped results](summary.csv)

Use `design=All` with `regime=All` for the combined totals. Counts in `hits` refer to account replays, while `hit_paths` counts distinct price paths. The `attacks` and `attack_net` columns refer to trades using U04-style fixed exits. U04 uses them throughout.
