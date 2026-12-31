# U04 future price scenarios | Fixed before testing

Use the original uncapped U04 strategy and unchanged entry, exit and adaptive sizing rules. Start every account at $1,000 with 1:500 modeled leverage. Compare P20 (2% ticket, 3% combined, 3% daily), P35 (3.5%, 4%, 4%) and P40 (4%, 4%, 4%). These are planned maximum risks. For each, compare the base $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee per ounce with a $0.32 spread and double slippage and fees. No broker connection or live orders.

Use 64 fresh draws numbered 271000 to 271063 in the MT5 block sampler. Each combines five-session blocks from the same 231-session 2026 gold archive. The 42-session synthetic timeline follows the archive for warm-up. It represents trading sessions without attempting to predict specific calendar dates. Rebuild higher timeframe bars before evaluating signals. Keep all 768 paths, paired across strategy settings and costs.

1. Mixed historical blocks, unchanged relative moves.
2. Upward pressure, adding +0.45% log return per session.
3. Downward pressure, adding −0.45% per session.
4. Rally then decline, +0.65% then −0.65% per session.
5. Decline then rally, reversing those signs.
6. Quiet range with 55% of sampled moves and 240-minute mean reversion.
7. Fast whipsaw with 145% of sampled moves and 35-minute mean reversion.
8. Alternating volatility, switching between 55% and 160% every seven sessions.
9. Sudden jump and recoil, one 0.65–1.40% log price jump every five sessions with a 70% retracement within 5–29 minutes.
10. Jump and continuation, the same jump followed by an additional 35% of its size.
11. Quiet then breakout, 21 sessions at 55% volatility followed by 125% and ±0.60% daily pressure.
12. Random direction, independently flipping the sign of each minute's sampled returns.

Up, down and reversal paths use the same 80% scaled innovations. The stated pressure is added to existing movement, so the realized direction can vary. Jumps move the opening quote as well as the rest of the bar, during the strategy's trading day. Keep the original direction for mixed blocks. All cases use relative moves, positive prices rounded to cents and rebuilt candle extremes.

Measure first-half, second-half and overall profit. The second half continues the same account. A consistent run earns positive net in both 21-session halves after costs. Report median, lower tail, maximum equity drawdown, 20% drawdown counts, and $4,000 milestones while flat. Flag any breach of the modeled margin stop-out threshold, end that trial and count the remaining capital as zero for stress accounting only. Do not discard failed paths. Separately resample the short recorded bid/ask archive under fixed and varying delays.

The scenarios deliberately have equal weight and share data. Fractions describe these trials only. The strategy was developed on the source archive. None of these tests supplies new live or demo evidence.
