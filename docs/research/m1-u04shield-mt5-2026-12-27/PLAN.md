# U04 protection and consistency study

## Scope and selection

Run the existing offline XAUUSD-STDc MT5 replays with $1,000, 1:500 modeled leverage and the same U04 entries, profit pause, stop, target, hourly expiry, adaptive sizing and daily limits. Use U04 and V04 as fixed controls. The new rule family caps position value and reduces the risk of trades during weak conditions. No use of the real trading terminal or external prices.

### Twenty-four versions

- Use only candles closed before the order and prices visible at submission. Skip entries when M1 ATR14 is below either 2 or 3 times the spread plus two adverse slippages and the fee, or when ATR14 is at least twice the preceding 60-minute average true range.
- For buys check the latest closed M5 and M15 candle bodies. For sells check M5 and M30. Count bodies pointing in the proposed direction. **Size** keeps all confirmations including zero. **One** requires at least one, **two** requires both. **Mixed** requires both unless a possible reversal qualifies. For the reversal, require at least one confirmation, ten or more immediate direction changes in the last 30 completed M1 returns, absolute net movement at most 25% of total absolute movement, and ATR14 at least 3.5 times the cost.
- Multiply the U04 stop budget and a new four-times gross position limit by the same factor. Halve once if fewer than two confirmations match. Halve once for a volatility ratio over 1.5 or ATR14 below 1.5 times the chosen minimum cost threshold. Halve once when the smaller of balance and marked equity is at least 4% below the closed balance peak. Existing positions count in full against this reduced order budget. Round new sizes down and keep orders unchanged in transit. The reduction never forces a sale.
- Keep the existing stop or trail from 1.25 times initial risk at 1.5 ATR spacing, or from 1.75 times initial risk with 2 ATR spacing. Only tighten to cover exit costs with room for execution. No new trailing logic for U04 or V04.

### Freeze before evaluation

Use 80 eligible sessions from 2025 and 106 February–June 2026 sessions. Test 2%, 3.5% and 4% ticket ceilings with 3%, 4%, 4% respective combined and daily risk budgets. Include base and higher costs ($0.22 or $0.32 spread, $0.10 or $0.20 adverse movement per fill, $0.07 or $0.14 round-trip fee per ounce). Also use 16 draws numbered 310000–310015 from February–June only, each transformed 12 ways, with both cost levels at 3.5%. The simulated price history and indicator warmup for those draws exclude July onward.

Require at least 15 trades in each historical base account, positive net in at least 8 of 12 historical accounts, and at least 80% of the early simulated accounts active. Rank eligible models by number of market types with positive median net at both costs, then by the lower of the two counts profitable in both halves. Break remaining ties with the worst of the 24 market and cost medians, then the median historical return minus drawdown, then ID. Freeze one version, recording any eligibility failure. Do not change the selection based on later results.

### Evaluation

Replay the 231-session February–December archive, restart in July, restart rolling 42-session accounts and test the 15 recorded quote sessions. Test 48 paired longer-block quote resamples to reduce the number of artificial joins. Check how results depend on individual dates. Test 64 new full-source draws 311000–311063 under 12 transformations, 42 sessions each, and assess 0.5%, 1% and 2% adverse jumps on historical holdings. Compare at all three risk ceilings. At 3.5% also test the four-times cap alone, the selected rule without the extra sizing reductions, without trailing, and without the directional entry requirement. These diagnostic comparisons will not select replacements.

For each tier, require eligibility, positive net in the July restart and higher-cost full history, positive median in each of 12 simulated market types at both costs, more accounts profitable in both halves than V04 and no higher median drawdown at each cost, positive original recorded quote net at main timing and at the median variable delay, and no more than 10% equity loss at the worst modeled 2% adverse gap. Count inactivity separately. These are research checks. No finite test can guarantee a gain under every market condition. Existing histories and scenario designs informed earlier studies.
