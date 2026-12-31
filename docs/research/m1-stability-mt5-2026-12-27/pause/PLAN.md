# Follow-up | A smaller size can delay the daily pause

J12 halved risk on expensive signals and opened 293 trades in 2026. Its parent T01A opened 253. One possible reason is that a smaller profit fails to reach the same 0.50% daily pause threshold. We chose this follow-up after seeing the first results.

Run a two-by-two comparison. Keep original stops and targets. Use the original or earlier pause at the first flat balance gain at or above the indicated threshold. The entry rule remains unchanged. A smaller threshold can reduce the number of subsequent entries while preserving protective stops.

| Model | Size when ordinary costs exceed 20% of ATR | Pause on daily gain |
|---|---:|---:|
| T01A | Usual | 0.50% |
| J12 | Half | 0.50% |
| F1 | Usual | 0.25% |
| F2 | Half | 0.25% |

The main comparison is F2 versus J12. Check F1 against T01A to see whether a pause helps independently of changing size. Report each of the four results on the same older, 2026, July restart, combined-cost, fixed quote, delay, omitted-day and two-month tests. Use 32 further price draws (IDs 224–255) with all eight transformations at 42 sessions under both costs. Compare the two changes directly, and compare F2 to T01A. No selection by the new simulated results. These research runs use simulated accounts.
