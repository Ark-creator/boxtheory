# U04 adaptive study | Rules before evaluation

All work uses local MT5 XAUUSD-STDc archives and simulated markets. No orders. Start at $1,000 with modeled 1:500 leverage. Preserve the original U04 signals, targets, 60-minute expiry, trading hours, daily pause and sizing tiers. Compare P20 at 2% per ticket with 3% combined and daily budgets, plus P35 and P40 at 3.5% and 4% per ticket with 4% combined and daily budgets. Amounts reflect planned stop loss including modeled execution costs. No increase above those tiers.

## Six changes

1. Require closed-minute ATR14 to cover 2, 3 or 4 times the decision spread plus two modeled slips and one round-trip fee.
2. Skip directionless range signals and abnormal spikes with recent ATR14 at least double the earlier 60-bar average. Use only completed candles.
3. For buys, require a bullish completed M5 or M15 candle. For sells, require a bearish M5 or M30. The stricter version requires both in each pair.
4. Reduce the existing U04 risk tier by half if ATR14 is below 1.5 times the entry threshold or above 1.5 times the earlier 60-bar average.
5. Cap gross position value at six times the smaller of equity and balance, including existing positions. Round lots down. Keep the order fixed in transit.
6. On later minute opens, trail using the latest closed ATR14. Test activation at 1.25 times original stop distance with 1.5 ATR spacing, or activation at 1.75 times with 2 ATR spacing. Only tighten, cover modeled exit costs and leave at least $0.20 of price room on both sides. Original target and expiry remain.

These form 12 combinations. Develop on the 80 eligible 2025 sessions and 106 February–June 2026 sessions, each from $1,000 under two cost settings and three risk profiles. Base spread, adverse slippage per fill and round-trip fee per ounce are $0.22, $0.10 and $0.07. Stress settings are $0.32, $0.20 and $0.14. For each of 12 development accounts compute net return in percentage points less maximum percentage equity drawdown. Rank by the mean of the worst score and median score, preferring candidates with at least 15 trades on every standard-cost account. Break ties in model order. Freeze the winner before subsequent tests. Selection identifies a comparison candidate only.

## Tests after selection

- Reproduce original U04. Compare full 2026, a July restart, and rolling 42-session periods with fresh capital. Test removing each modification separately at 3.5% as a diagnostic.
- Evaluate 64 new five-session block draws, numbered 281000–281063, under the same 12 transformations as the previous U04 market study. Use identical prices for every candidate, tier and cost setting. Carry the same account through both halves. Test paired net profit, equity drawdown and how often both halves earn positive net. Count any margin stop-outs as failed trials. Check $4,000 while flat.
- Check 15 recorded quote sessions at multiple delays and compare 48 fresh resampled quote paths. Apply sudden price jumps to held positions as a separate stress test.
- Only describe a profile as a consistent improvement if it improves median net and the count of profitable halves together at both candle cost settings, has positive median net under both, has positive median quote-path net at both timings, and has no higher median simulated drawdown or July restart drawdown than U04. Report historical profit sacrificed separately. No result authorizes live deployment.

Historical data has informed past research. July–December is excluded from this selection but has been seen in earlier studies. Resampled paths share information and do not estimate future probabilities.
