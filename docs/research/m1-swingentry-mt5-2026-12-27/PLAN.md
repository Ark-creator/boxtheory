# Swing entries on XAUUSD-STDc

## Decisions made before evaluation

Compare the original H01 hybrid, H01D2 with its trend branch disabled, and one refinement of H01D2. Keep its original swing classification and untrailed stops, targets, session limits, gross cap of six times the smaller of equity and balance, 1:500 modeled leverage, $1,000 start and risk tiers. At most 2%, 3.5% or 4% per trade before costs and fills change, with combined and day budgets of 3%, 4% and 4% respectively. Planned stop risk includes modeled execution costs. No terminal or order access.

For the 12 variants, define the previous range with the 12 closed one-minute bars immediately before the three latest completed minutes. For a buy, reject a push above the range high in those three minutes that closed back at or below that high. Mirror all tests for a sell. Detect a supportive reversal if price broke below the range low and closed back at or above it. Use the latest completed close for these tests.

- **Veto** uses the above rejection alone. **Close** also requires either a supportive reversal or a bullish last candle closing in its upper 30% for buys. **Room** also requires a supportive reversal or at least half an ATR of room back to the old high for buys.
- Reject moves in the entry direction greater than 1 or 1.75 ATR over the latest three closed minutes. Use completed 14-minute ATR.
- Reject a spread plus two modeled slippages plus round-trip fee above 10% or 16% of the distance from decision quote to initial stop. Apply this before submission. Do not change an order in transit.

Rank on 80 archived 2025 sessions and 106 February–June 2026 sessions only, across both cost levels and three risk settings. Prefer candidates with 15 or more trades per base account and activity in every stressed account. Rank by the average of the minimum and median of percentage net return less maximum percentage equity drawdown. Resolve ties by model ID. Freeze the best research candidate even if no model is eligible. Treat ineligible candidates as failures. Running costs per ounce use $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee, raised to $0.32, $0.20 and $0.14 in stress.

## Tests after selection

Compare whole-period replays and July restarts, overlapping and non-overlapping 42-session restarts, gap shocks, 15 actual December quote sessions under different execution delays, 48 new paired 42-session rearrangements of those days at two timings, and 64 new draws numbered 301000–301063 across 12 transformations of five-day blocks. The source histories have been used in previous studies. All 12 transformations per draw share the same sampled source. Never treat profitable path counts as probabilities. Test removing individual filters at 3.5% for attribution only.

For a profile to pass this research screen it must be eligible, finish positive on the July restart and the original 15-day quote tape at main timing, have positive medians at both simulated price cost levels and both resampled quote timings, beat H01D2 on counts of paths profitable in both 21-session halves at both price cost levels, and have no greater median equity drawdown there than H01D2. Report inactivity separately. Passing would still require validation on new quotes. No live deployment.
