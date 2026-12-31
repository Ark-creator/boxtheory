# Independent buy and sell rules for MT5 gold

Freeze the comparisons before observing the results. Use only archived XAUUSD-STDc candles and quotes, with a $1,000 equivalent account and 1:500 leverage. Allow new entries from 09:00–11:59 and 15:00–18:59 broker time. Leave management active during the break. All models keep the shared 4× gross ceiling and the existing 3.5% per-ticket, 4% combined and 4% daily planned stop budgets or reduce them. E03Q is the reference for all changes. EGuard is the unchanged guarded U04 comparison. No broker access or orders.

## Entries

BuyOnly and SellOnly replay the corresponding original E03Q signals in isolation. The other tests share one account. The strategy's existing opposite-position rules stay in place. In the three buy tests replace E03Q buys with the indicated setup and keep the original sells. Use completed candles only and inherit existing structural stops, targets, quality filters, daily pause and time exits. A new buy requires a bullish M1 body of at least 0.25 ATR, a close in the upper third of the range, ordinary volatility and no opposing combined H1/H4 trend.

- Reversal requires the preceding candle to have undercut 30-minute support by at least 0.10 ATR and closed above it. The confirmation candle closes above the preceding high.
- Retest requires a close above prior 30-minute resistance in the previous three candles and a prior close still above it. The confirming low tests within 0.30 ATR of the old resistance and closes above it with M5 or M15 bullish.
- Trend requires aligned H1 and H4 uptrends, bullish M5 and M15 bodies, and a close through a ten-minute high with body at least 0.50 ATR.
- BuyMix combines the replacement setups in that priority order. AddBuys keeps all original trades eligible and adds the new setups. Existing sell proposals take priority at simultaneous signals. Allow one new proposal per setup every five minutes.
- Bear keeps the original buys and requires a bearish M1 and M5 candle and at least one bearish M15 or M30 candle for sells. EntryPair combines the Bear sell stream and BuyMix.

## Direction-specific exits and risk

Use the original E03Q signals for the following single-change tests. Keep the original initial stop and target. BuyEarly, BuyLate, SellEarly and SellLate change only the named direction. Early begins trailing after one initial stop distance in profit with a 1.25 ATR gap. Late starts at 2.25 initial stop distances with a 2.5 ATR gap. The original starts at 1.75 with a 2 ATR gap. Tighten only when the new stop covers modeled exit costs. TrailPair uses early buys and late sells.

BuyRisk halves the E03Q buy budget and buy gross ceiling. SellRisk multiplies only the sell limits by 0.75. RiskPair applies both multipliers. These are directional maximums at order time. They do not increase combined or daily limits.

Split is the primary combined experiment. It uses EntryPair, TrailPair and RiskPair together. The individual tests are diagnostic. Keep every variant in the results regardless of performance.

## Evaluation

Reproduce both earlier controls. Recheck the 2025 archive, February through June 2026, the July restart and all 231 sessions. Compare 84 overlapping historical restarts of 42 sessions and spreads up to two cents from each center. Replay 576 new 42-session price paths starting at draws 352000 and 353000, with 12 transformations each. Verify prices, coverage and early orders before and after truncating later data. Report idle accounts separately. Test the recorded 15-session bid and ask archive with fixed and 64 variable timing schedules at two costs, and sudden adverse jumps separately. Check for any new independent demo data.

Apply nine research checks against E03Q. Seek positive profit exceeding E03Q at both costs in the full replay and separately on the July restart, nonnegative net at both costs in 2025, no larger full standard-cost drawdown, more simulated paths profitable at both costs, positive simulated median net at each cost, no deeper worst simulated drawdown, positive medians on the recorded delay replays at both costs and no more than 10% immediate loss on a 2% adverse jump. Record any $4,000 flat-balance hits. No result establishes live profitability.
