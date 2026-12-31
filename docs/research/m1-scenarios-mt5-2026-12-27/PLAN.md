# Can S06 and P12 withstand different gold markets?

Freeze the two existing strategies with original entries and fixed exits. Generate 64 paths per scenario using NumPy PCG64, master seed 20261227. Each starts at the end of the verified full candle archive with the same completed higher-timeframe context. Preserve broker times within each day. Use 21 and 42 weekday sessions as approximations of one and two months, with the first horizon a prefix of the second. No holiday forecast.

1. Mixed blocks. Resample consecutive five-session blocks of gold M1 data and chain relative price changes.
2. Upward drift. Add +0.6% daily log drift to 70% of the resampled movement.
3. Downward drift. Mirror the upward path's log increments, reversing highs and lows as well.
4. Trend reversal. Switch drift direction after 21 sessions. Randomize the first direction.
5. Quiet range. Attenuate fluctuations and pull prices toward a moving center.
6. Whipsaw. Amplify fluctuations and reverse the sign of recent movement over a shorter horizon.
7. Shock and recoil. Add large discontinuities during trading hours and partial rebounds to the mixed path.
8. Random direction. Randomly reflect each minute's movement to disrupt the original directional signals.

The same base sample is shared across variants within a replicate. No weights are assigned to the scenarios. These are constructed examples, with no claim to forecast their frequency. Include an additional motionless-price control outside the eight groups.

Each account opens at $1,000 with modeled 1:500 leverage, unchanged 0.50% to 2% sizing, both 3% planned loss budgets and the original daily pause. Use base spread $0.22, adverse fill $0.10 each side and round-trip fee $0.07 per ounce. Repeat with spread $0.32 and twice the slippage and fees on exactly the same markets. Include zero-trade paths. Rebuild M1 signals and every higher timeframe. Do not shuffle trade outcomes or increase risk to reach the goal.

Report $4,000 at the end, any flat minute ending at $4,000 or more, profitable, losing and flat counts, drawdown, extremes, medians and matched differences. A single losing path disproves profitability in every modeled situation. Check historical parity, unchanged signals on truncated paths, ledger reconciliation and repeatability. Separately resample December MT5 quotes to distinguish original and tighter quote refresh policies. Do not pool the quote and candle experiments or change the forward-test roster.
