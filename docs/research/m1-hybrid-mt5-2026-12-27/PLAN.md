# Hybrid U04 and V04 | Pre-evaluation plan

Each account starts with $1,000. Use 1:500 modeled leverage on XAUUSD-STDc, a 2% ticket ceiling with 3% combined and daily budgets or 3.5% and 4% ticket ceilings with 4% combined and daily budgets. Preserve U04's adaptive loss tiers, profit pause, position addition rules, original stops, targets and expiry. Cap every hybrid order at six times the smaller of balance and equity across all open positions. These experiments will not connect to a broker.

## Signal choice

At each proposed entry, measure efficiency as the net change divided by the sum of absolute changes in the last 30 completed M1 returns in dollars. Count immediate sign reversals over those returns. Measure ATR14 from closed bars relative to the current spread plus two adverse slippages and the round-trip fee. Never use the generator’s scenario label or any future candle to pick a branch.

- Skip when ATR14 is below the chosen minimum multiple of trading cost or is at least double the preceding volatility reference. The reference is the earlier 60-minute mean true range.
- Prioritize the swing branch if at least ten sign reversals occurred, absolute efficiency is at or below the chosen cutoff and ATR14 meets the higher swing threshold. Use U04’s existing entries and sizing with the gross cap.
- Otherwise require at least 0.20 directional efficiency in the trade direction. Apply V04’s additional volatility sizing and relax confirmation to one completed bullish M5 or M15 for buys, one bearish M5 or M30 for sells. Skip unclear conditions.
- Fix the branch at submission. Trail only trades on the selected branch, starting at 1.75 times the original stop distance with two closed ATRs of spacing, after exit costs are covered. Never widen an existing stop.

Compare three pairs of minimum and swing ATR thresholds (2 and 3.5, 3 and 5, 4 and 6), two efficiency cutoffs (0.25 and 0.40) and two branches eligible for trailing (trend or swing). Rank 12 candidates on the 80 archived 2025 sessions and 106 February–June 2026 sessions only. Use three risk settings and two cost levels on each period. Prefer at least 15 trades in every base account, with both branches active across the base development runs. Score each account by net percentage return less percentage equity drawdown. Rank by the average of the minimum and median scores, breaking ties by model ID. Freeze a single candidate even if none is ready for live trading.

## Evaluation

Compare frozen hybrid, unchanged U04 and frozen V04 on full 2026 history, a July restart, rolling 42-session accounts, 15 recorded MT5 quote sessions, 48 fresh paired resampled quote paths, adverse jumps, and 64 new draws (291000–291063) under 12 price transformations. Base and higher costs per ounce respectively use spreads of $0.22 and $0.32, adverse slippage of $0.10 and $0.20 each fill and round-trip fees of $0.07 and $0.14. Prior research used the source data. New paths are dependent stress tests. No live validation is available.

Require positive median net at both candle cost levels and both quote timings, more paths with both 21-session halves profitable than each benchmark at both candle cost levels, July restart net above zero, and median simulated drawdown no greater than U04 at either cost. Also show differences in historical drawdown and net. At 3.5% test disabling either branch and changing trailing to all or none on matching paths as diagnostics. No changes based on these evaluation results.
