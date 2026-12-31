# Test plan for switching between F120 and A120

Use saved MT5 XAUUSD-STDc prices only. No terminal connection or live execution. Leave the locked demo comparison and older studies unchanged. Freeze these rules before reading new results. Previous studies influenced the design. All reused archives are research data.

## Rules

Compare F120, A120 and J18 with M12 and M48. Start each P35 account with $1,000 and modeled leverage of 1:500. Preserve tiered order risk up to 3.5%, combined and daily budgets of 4%, position and time limits, original stops and targets. For M12 the gross ceiling is 12×, for M48 it is 4.8×. Use the lower of balance and equity to size a new order. No forced liquidation on a change in the limit.

1. Keep existing proposals first. At otherwise unused minutes add a breakout after a close through the previous 30 completed M1 candles, excluding the signal candle. Require the existing H1 and H4 trend to agree with M5 and M15 candle directions, a directional body of at least 0.40 ATR, the close in the final quarter of its range, and 30-minute directional efficiency of at least 0.20. Reuse the structural stop, obstacles and target rules. No extra strong-signal bonus for new entries.
2. Reject signals when ATR14 is below 1.5 times estimated round-trip costs or the volatility ratio reaches 2. Cap new exposure at 2× after a 4% decline from peak closed balance, volatility ratio above 1.5 or a final true range of at least 2.4 ATR. The ratio compares ATR14 with the preceding 60 true ranges.
3. For the new breakouts, use A120's R03 sizing rule. For original signals, allow F120 sizing when the last 30 minutes have at least ten changes of direction, absolute directional efficiency at most 0.20, ATR at least three times trading cost, and a final candle pointing with the order. Otherwise apply A120 sizing. M48 caps every route at 4.8×. Directional efficiency is net movement divided by total absolute movement.
4. Keep each fill's route for trailing. Once a gain reaches the specified multiple of initial price risk, trail at a distance based on the latest closed ATR. For swing entries use 1.25R and 1.5 ATR. For added trend entries use 2R and 2.5 ATR. For protected entries use 1R and 1.25 ATR. Otherwise use J18 exits. Never loosen a stop and require estimated exit costs to be covered.
5. Compare three removals at the M12 limit. D1 removes added trend entries. D2 keeps swing trailing but replaces F120 sizing on swings with A120 sizing. D3 restores the original J18 trailing policy on all routes. These diagnostics cannot replace the primary rules in this test.

## Evaluation

Report 2025 and early 2026, 231 sessions from February 2 to December 22, 2026, a July 1 restart, 84 overlapping 42-session restarts, recorded bid and ask on 15 December sessions with fixed and 64 varied delays, and separate adverse jumps of 0.5%, 1% and 2%. Base spread, slippage per fill and round-trip fee per ounce are $0.22, $0.10 and $0.07. Higher costs use $0.32, $0.20 and $0.14. Quote tests preserve the observed spread.

Use 32 new five-session block draws and 16 new pairs of 21-session blocks for each of 12 existing transformations, paired across strategies and costs. Keep the calendar and transformation definitions from the earlier studies. Reject duplicate price fingerprints. Retain the original controls. Check that appending later prices cannot change first-half orders on sample paths.

For each primary strategy, check higher full net than J18 at both costs, drawdown at most 10% in both full accounts, positive July net at both costs, positive 42-session restart medians at both costs, positive main and variable quote medians at both costs, loss at most 10% on the 2% jump, positive medians for every simulated condition at both costs and block lengths, and more than half the paired paths beating both F120 and A120 in each design and cost. These are research checks. No degree of success establishes profitability on future prices.
