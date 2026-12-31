# W6 across markets | Comparison plan

Keep S06, P12 and W6 unchanged and simulate the other 30 combinations of W6’s five features. Each mask is the sum of its active rule numbers. S06 is 0 and W6 is 31. P12 remains a separate loss-streak benchmark. Use the prior offline MT5 XAUUSD-STDc data, including assumptions of $1,000 initial capital, 1:500 leverage, 2% maximum planned entry risk, 3% planned combined and daily loss budgets and the 1% pause when flat. Evaluate the $4,000 goal on each one- and two-month restart.

| Number | Feature |
|---:|---|
| 1 | Exclude extreme conditions from the original signals. |
| 2 | Add W6's EMA25 trend pullbacks, preserving original signals including range trades. |
| 4 | Reduce risk in elevated volatility. |
| 8 | Take half the volume off at 1.5 times the original price risk. |
| 16 | Filter spread and bid displacement and use the tighter E3 quote refresh on ticks. |

Select a single new combination on two previously studied samples only, the 80 eligible 2025 sessions and the 106 February–June 2026 sessions. Recompute features independently for both. Run each with base cost and with doubled fees and slippage. Score the worst of the four net profits in dollars divided by the corresponding number of sessions. Require all four nets positive, at least 40 trades per run and maximum equity drawdown below 20% in each. Among eligible new combinations use highest score, then lowest worst drawdown, then fewest changes and smallest mask. If none qualify, still report the highest-scoring new candidate, clearly marked ineligible. Retain the selection regardless of later results.

Replay July–December separately from flat, as well as the full 231-session history, spread and cost stresses. Report every mask and the within-pair effects of toggling each rule. Use a full account replay including changed trade eligibility and size. All comparisons remain exploratory because these dates informed earlier decisions.

Compare the four focus strategies on complete 2026 calendar starts, including the subset starting in July or later, 21- and 42-eligible-session starts in 2025, and 32 new draws per each of the previous eight artificial markets using replicate IDs 96–127. Replay the synthetic candles under base and adverse costs. Include flat starts. Count $4,000 at the end of a minute with all tickets closed and separately at the horizon. Check original December quotes, randomized timing shared across accounts and day omissions. Simulated 21/42-session horizons approximate one and two months.

Keep the challenger for additional research only if it passes the early screen, has positive July restart profit and 2026 stressed profit, improves on W6’s median 42-session balance and profitable count in both the older and simulated samples, has a majority profitable in both, stays below 20% full-history drawdown and produces positive December quote net at each 50, 150 and 300 ms price check with 250 ms transit and under median randomized timing. These screens cannot authorize live use.
