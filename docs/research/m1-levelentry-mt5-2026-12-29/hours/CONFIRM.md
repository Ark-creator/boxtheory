# Fixed test for the midday exclusion

Keep only the broker-time 12:00–14:59 exclusion for this follow-up. It improved the two parents on both the historical full standard-cost accounts and the first batch of simulated paths. We already know it lost money on the 15-session quote sample.

Use 48 further sequences (seeds 346000 and 347000 onward) with 12 transformations each. Compare E03Q and UE48 trading all eligible hours to the same strategies skipping this one block. No tuning, no changed position sizing. Assess the number of paths profitable at both cost levels, the standard and higher-cost median net results, and the worst drawdown. Use all 84 historical restarts and ten spread and cost settings for sensitivity. These prices reuse the same real history and cannot replace an independent demo sample.
