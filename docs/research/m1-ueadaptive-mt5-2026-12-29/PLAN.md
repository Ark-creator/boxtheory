# Adaptive U04 and E03Q test plan

Freeze these settings before viewing results. Use only archived MT5 XAUUSD-STDc inputs. All accounts start at $1,000 with 1:500 margin, P35 stop budgets of 3.5% per order, 4% combined and 4% per day. Preserve existing strategy limits. Keep the originals unchanged. Do not connect or place orders.

## Model choices

- E03Q at 4× is the consistency benchmark. U04 is the historical profit benchmark.
- UEdef keeps E03Q exits and sizing with additional reductions during weak conditions and drawdowns. This comparison isolates the effect of turning on aggressive trading.
- UE48 is the primary trial. It can switch to U04 sizing with a 4.8× maximum at entry. UE80 changes this ceiling to 8× for a higher exposure stress test.
- Use only observations available before order submission. The completed one-minute candle must point in the trade direction. The last ten minutes must move in that direction by at least 20% of their absolute path. Require at least one matching M5, M15 or M30 body and no strong opposing hour. Require a swing from the prior twenty minutes, frequent turns with little net movement in the last thirty minutes, or a move through the previous candle extreme with modest hourly direction. Require ATR of at least three round trips, volatility ratio no higher than 1.5 and last true range below 2.4 ATR. Keep E03Q reversal confirmation. Require less than 2% drawdown from peak closed balance using the smaller of balance and equity.
- When those conditions hold, UE48 and UE80 use the original U04 size budget with the stated gross ceiling and U04 fixed exits. Otherwise use E03Q including its filters, quality sizing and profit trailing. Further halve E03Q size in quiet or indecisive conditions, or with strong opposing hourly movement. At 2% drawdown multiply the defensive size by 0.75, at 4% use 0.5 and at 6% use 0.25, in addition to E03Q's reductions. Each position keeps its original exit policy.

## Checks

Compare standard and higher costs over 80 sessions in 2025 and 231 sessions in 2026. Restart the account in July and evaluate overlapping 42-session restarts. Compare nearby spreads. Check for price or signal leakage with truncated histories. Show the incremental result of enabling aggressive trades. Stress sudden adverse gaps of up to 2%. Reuse saved bid and ask prices with fixed and variable delays. Check for unused real history separately.

Run 576 new price paths from 48 sampled sequences across 12 price conditions, with no selection based on the outcome. These reuse observed bars. They cannot replace an independent forward sample. Record results at both costs on identical paths and count gains in both 21-session halves and any $4,000 flat balances.

For an adaptive trial to advance, require more net profit than E03Q at both costs in both full and July-restarted 2026 history, nonnegative 2025 net at both costs, no larger full standard-cost drawdown than E03Q, at least as many 42-session paths profitable at both costs as E03Q with positive median at each cost, and no worse worst simulated drawdown. Also require a positive median net on recorded quotes across delay schedules at both costs and at most 10% immediate equity loss under a 2% gap. These are research screens only. Real-money suitability cannot be inferred from these results.
