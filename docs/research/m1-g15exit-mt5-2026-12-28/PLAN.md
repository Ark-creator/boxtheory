# G15D4 with J18 exits and a 4.8× exposure ceiling

## Fixed comparisons

Run one paired experiment using only archived MT5 XAUUSD-STDc prices. Use P35 with $1,000 starting capital, modeled 1:500 leverage, 3.5% maximum planned risk per ticket and 4% combined and daily budgets. Preserve trade proposals, targets, stops, time limits, lot rounding and portfolio constraints. Do not change the locked demo comparison.

| Policy | Protective entry and sizing rules | Maximum gross exposure | Trailing stop |
|---|---|---:|---|
| G15D4 | G15D4 | 4× | All entries |
| GJ4 | G15D4 | 4× | J18 |
| G48 | G15D4 | 4.8× | All entries |
| GJ48 | G15D4 | 4.8× | J18 |

Compare GJ4 with G15D4 and GJ48 with G48 to isolate the exit change. Compare G48 with G15D4 and GJ48 with GJ4 to isolate the exposure change. Use J18, F48 and U04 as additional unmodified benchmarks. Do not fit or select settings based on the results.

G15D4 rejects entries when the M1 ATR14 is below twice trading cost or at least twice the preceding 60-minute reference. It halves both planned size and exposure for each applicable condition. These are weak candle confirmation, unusually low movement relative to costs or elevated volatility, and a decline of at least 4% from peak balance. G15D4 requires no particular directional confirmation to enter.

Both exit rules can tighten stops once a gain reaches 1.75 initial risk distances. They use two closed-bar ATRs of space, require estimated exit costs to be covered and cannot loosen the original stop. J18 keeps the original stop on directional moves except during shocks. At entry classify shocks first, then directional movement with signed 30-minute efficiency at least 0.25 and positive signed 10-minute efficiency. Use only completed candles and quotes available at submission.

## Evidence

Use 80 sessions of 2025, 106 through June 2026, the full 231-session 2026 replay, the 125-session July restart and 84 overlapping 42-session restarts. Test fixed and 64 variable execution delays on the same 15 recorded sessions and separate adverse price jumps up to 2%. Standard candle spread, adverse adjustment per fill and fee per ounce are $0.22, $0.10 and $0.07. The higher-cost assumptions are $0.32, $0.20 and $0.14. Use observed spreads on recorded quotes.

Use 32 fresh five-session block draws and 16 fresh pairs of nonoverlapping 21-session blocks for each of 12 transformations. Every 42-session price path is shared by all seven accounts at both costs. Check price fingerprints against previous studies and test first-half decisions without the remaining prices on selected paths. Reusing price history cannot establish future probabilities.

For each new policy compare with G15D4. Check for higher full net at both costs, positive July net above G15D4 at both costs, full drawdown at most 10% at both costs, positive rolling median at both costs, positive recorded main net and delay median at both costs, worst loss at most 10% on the isolated 2% shock, positive median in all conditions at both costs in both simulation designs, and a larger count of paths profitable at both costs in each design. Show the separate results regardless of the number passed.
