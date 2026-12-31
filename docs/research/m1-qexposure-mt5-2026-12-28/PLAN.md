# Increasing gold exposure while testing consistency

## Decisions made before observing new results

Use the unchanged G15D4Q and E03Q quality-based strategies and E02, the historical profit leader in the previous sizing test. Keep their entries, exits, quality scores, drawdown reductions, targets, stop movement, concurrency and original P35 risk rules. All experiments are offline on saved MT5 XAUUSD-STDc data. Start each account with $1,000 and model 1:500 leverage. Leave the locked demo comparison and live account alone.

Exposure is the total value of the proposed order and existing open lots divided by the smaller of balance and equity when placing the order. A 4× ceiling at $1,000 permits up to $4,000 of gross position value. Only the gross ceiling changes in this test. Retain 3.5% maximum planned loss per ticket, 4% combined and 4% per day. No version multiplies the stop budget. The actual position is limited by the available gross capacity, risk budget and downward rounding to 0.01 lots.

Apply these five settings to each family. F is its original sizing factor after protection and quality reductions. Subtract open lots before placing a new order. The rapid-reversal filter remains active on E03Q and the range filter on E02.

| Suffix | Maximum gross at order | Purpose |
|---|---|---|
| None | 4 × F | Unchanged comparison |
| X48 | 4.8 × F | Raise capacity 20% |
| X60 | 6 × F | Raise capacity 50% |
| X80 | 8 × F | Double capacity |
| C48 | Smaller of 8 × F and 4.8 | Test greater capacity for reduced orders with a ceiling on total exposure |

Compare each setting with its own original on identical prices. C48 can enlarge trades already reduced for weak conditions. Check it separately against X48 and X80. Measure actual sizes and changes to later fills. Report net profit after costs, maximum equity drawdown, profitable 42-session periods, results in both 21-session halves, and losses during gaps and delayed execution. Keep all settings fixed.

## Evidence and checks

Use 80 sessions from 2025, 106 through June 2026, 231 from February through December 2026, a 125-session July restart and 84 overlapping 42-session restarts. Candle spread, adverse adjustment per fill and round-trip fee per ounce are $0.22, $0.10 and $0.07 or $0.32, $0.20 and $0.14 at higher costs. On recorded bid and ask quotes keep observed spreads and test 15 sessions, fixed timing and 64 variable delay schedules under both costs. Apply separate adverse jumps of 0.5%, 1% and 2% to exposed portfolios at each minute open.

Create 32 sequences of five-session blocks and 16 pairs of nonoverlapping 21-session blocks from July onward. Apply 12 price conditions to each to obtain 576 new 42-session price paths. Repeat the previous sizing study’s 576 primary paths to check stability. Compare all models at both costs on the same prices. The earlier paths are a separate check. These related samples cannot give real-world probabilities.

Carry forward the eight research checks. For each change require greater full-period net than its parent at both costs, full drawdown at most 10% at both costs, positive July net above the parent at both costs, positive rolling median at both costs, positive fixed and variable-median quote net at both costs, at most 10% loss on a 2% adverse jump, positive median in all twelve simulated conditions in both designs at both costs, and more paths profitable at both costs than its parent in each design of the new batch. Require all eight for promotion. Also report how often more profit and less drawdown occur together, and whether each version earns more at both costs on the same path.
