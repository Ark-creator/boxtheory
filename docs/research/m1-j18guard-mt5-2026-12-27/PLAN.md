# J18 entry and exposure study

The purpose is to test whether reducing risk on expensive or conflicting signals can make J18 more consistent without giving up historical profit. All computations use MT5 XAUUSD-STDc archives. The account starts at $1,000 with modeled 1:500 leverage. Preserve P35 at 3.5% maximum planned risk per ticket, 4% combined and daily budgets, and up to 4× gross position value at submission. Compare J18, U04 with the same gross cap (J12D1), G15D4 and one selected variant. Leave their implementations unchanged. No orders.

## Candidate rules fixed before fitting

Keep J18 entries, initial stops, targets, adaptive trailing and expiry. At each proposed entry calculate cost as observed or modeled spread plus twice adverse slippage per fill plus the round-trip charge. Use completed candles. Skip entries if ATR14 is less than 1.5 times cost. Halve risk when ATR14 is less than 2, 3 or 4 times cost.

Count signals against the proposed trade direction. One vote each comes from the last ten completed M1 returns, the twenty returns immediately before those ten, and the last completed M5 candle. A return block votes against the trade if net progress against it reaches 20% of total absolute movement. A candle votes against if its body points the other way. With at least two votes against, either skip the trade or halve exposure.

Optionally halve exposure when the smaller of balance and equity is 4% or more below peak closed balance. Each halving applies to both the ticket budget and combined gross limit. Reductions multiply. Existing positions consume capacity. Orders freeze at submission. All twelve combinations are defined without consulting the new results.

## Choice

Use only the 80 eligible 2025 days and the first 106 eligible 2026 days through June. Test each complete period and split each into non-overlapping blocks of 20 sessions, including six remaining days in the last 2026 block. Reset to $1,000 per block. Base costs per ounce are $0.22 spread, $0.10 per fill and $0.07 fee. Higher costs use $0.32, $0.20 and $0.14. The same price blocks are replayed at both costs.

Prefer candidates retaining at least 80% of J18’s February–June standard-cost profit, making 40 or more trades in each complete period at standard cost and keeping drawdown at or below 10% in all four complete period and cost combinations. Among eligible candidates prefer more blocks profitable at both costs. Break ties by the larger average of the two worst block results, using the worse net of the two cost levels per block. Then prefer greater total net across the four continuous tests and lower ID. If none qualify, compare the first by the same ranking as an ineligible diagnostic. Lock the selection before the next comparisons.

## Evaluation

Replay 231 sessions, the July restart and 84 overlapping 42-session windows starting from July at both costs. Compare main and variable delays on recorded bid and ask quotes. Stress historical holdings with 0.5%, 1% and 2% adverse jumps. Use 32 new draws numbered 325000–325031 of five-session price blocks with 12 transformations, plus 16 separate pairs of 21-session blocks from July onward. Compare every model on identical price paths and both costs. No further parameter selection.

Require an eligible candidate, full net at least J18's with drawdown no higher at both costs, positive July restart and positive median rolling result at both costs, positive recorded net at main timing and median variable timing at both cost levels, a worst 2% gap loss within 10%, positive median in all conditions across both path designs and costs, and at least as many paths profitable in both halves as J18 in all four comparisons. Passing would still need prospective testing.

Earlier studies saw the archives. Neither reordering prices nor changing parameters creates fresh market evidence. A separate frozen comparison will require later demo quotes.
