# U04, G15 and G15D4 adaptive study

## Design fixed before fitting

Use the original buy and sell plans for MT5 XAUUSD-STDc, $1,000 starting balance and 1:500 modeled leverage. Retain U04’s original stops, profit targets, position additions, loss tiers, one-hour expiry and daily controls. Gross position value across all open tickets at order time cannot exceed four times the smaller of balance and equity. Preserve U04, G15 and G15D4 as controls. Compare an additional U04 with the same four-times cap to isolate the effect of changing the rules. No new capital or broker orders are involved.

### Determine conditions when a trade is proposed

Only use completed candles and the quote available for the decision. For each lookback, efficiency is the net close movement divided by the sum of absolute close movements. Measure the last 30 and 10 minutes, and the 20 minutes immediately before the last ten. Positive signed efficiency points in the trade direction after multiplying by +1 for buys or −1 for sells. Count immediate sign reversals over the last 30 returns. Confirmation checks the latest completed bullish M5 and M15 candles on buys, or bearish M5 and M30 candles on sells.

Skip proposals when ATR14 is below twice cost or at least double the 60-minute reference true range preceding the ATR. Cost is spread plus adverse slippage for two fills plus a round-trip fee. Apply the first matching condition below. A failed test in a branch rejects the trade.

1. **Shock** applies if the ATR ratio exceeds 1.5 or the last candle’s true range reaches 2.4 ATR. Require both confirmations.
2. **Drive** applies if 30-minute efficiency in the trade direction reaches 0.15 or 0.25 and the last ten minutes also favor the trade. Use U04’s original target and fixed stop. Require zero or one confirmation.
3. **Swing** requires ATR of at least 2.5 or 3.5 times cost. Either the earlier 20 minutes had efficiency at or below −0.20 followed by ten minutes at or above +0.20 in trade direction, or the 30-minute window has at least ten reversals with absolute efficiency at most 0.20. Allow incomplete confirmation at reduced size as in G15D4.
4. **Mixed** covers everything else. Require one or two confirmations.

Halve both the U04 ticket budget and the four-times limit once for a shock or ATR below three times cost. Halve again for incomplete swing or mixed confirmation. Halve once more if the sizing basis is at least 4% below the closed balance peak. Subtract existing lots and round new lots down. Freeze the chosen branch and submitted order before arrival. For every branch except drive, allow the G15 trailing stop once favorable movement reaches 1.75 times initial risk with two closed ATRs of spacing. Never loosen a stop.

### Selection

Test the 16 combinations on 80 eligible 2025 sessions and 106 February–June 2026 sessions, with trade ceilings of 2% (3% combined and day budgets), 3.5% and 4% (4% combined and day budgets). Base spread, slippage per fill and round-trip fee per ounce are $0.22, $0.10 and $0.07. Stress values are $0.32, $0.20 and $0.14. Add 16 draws numbered 320000–320015 over February–June data only, each transformed 12 ways at 3.5% with both costs. Use pre-July warmup.

Prefer at least 15 trades in each historical base account, eight or more positive historical accounts of 12 and at least 80% active simulated accounts. Rank by the number of market types with positive medians at both costs plus the number of profitable historical accounts. Resolve ties by the lower of the two counts profitable in both halves, then median historical percentage return minus drawdown, worst simulated market median and model ID. Freeze the top candidate even if none qualify.

### Evaluation

Compare all four models across 231 historical sessions, July restarts, rolling 42-session accounts, the 15 original recorded sessions and variable delays, 48 balanced quote resamples, isolated gaps, 64 fresh draws numbered 321000–321063 with 12 price transformations, and 32 additional pairs of 21-session blocks drawn from July onward at 3.5%. At 3.5% test U04 with only the gross cap, all stops fixed, all stops trailed, and disabling the swing exception (route to mixed). Do not select new settings on these checks.

Evaluate each profile using ten criteria. Require development eligibility, full net at least as high as U04, full maximum equity drawdown no higher than G15, positive net from July, positive full net at higher costs, positive median in each of twelve markets at both cost levels, more runs profitable in both halves than G15 at each cost level, positive recorded net at main timing and at the median variable delay, and at most 10% modeled loss in the worst 2% gap. Also report the trade-off relative to capped U04. No sample can establish profits in all future conditions.
