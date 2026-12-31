# Independent M1 entries while trades are open

This is an exploratory replay of previously studied data. The effect of relaxing spacing and the profit gate has been inspected on Round 19. These rules describe the comparisons before running the new conditional swing entries. No automatic opposing pair or daily frequency target.

Keep the archived $1,000 equivalent account, 1:500 leverage, 0.50% planned risk per ticket and four positions maximum in total. Use 2R and 3R caps, the existing barriers and 30-minute expiry. The original guards on ownership, SL/TP protection, daily limits (eight entries and three losses), pending orders, price, margin and end of session remain. Evaluate once per closed M1 candle. No entry on an exit minute.

- Classic admits only the existing direction. Each open trade must be at least 0.25 times its initial stop distance ahead. Separate entries by three minutes.
- Independent accepts any new qualified signal even if an older position is losing or facing the other way. A new M1 decision is enough.
- Covered uses independent timing and allows opposite positions. Only same-direction trades must already cover the estimated remaining slippage and fee.
- Swing adds a confirmed opposite reversal to Independent. A regular signal always takes priority. Otherwise, a bullish candle must close above the preceding bearish candle's high, or a bearish one below the preceding bullish candle's low. Require a still-open opposing ticket, use the existing ATR, swing stop and obstacle logic, and give the new trade a separate stop, target and expiry.

Compare the change on Round 19. Use LocalRange15 and Study9 as further checks that independent signals can open opposite trades. Include the full broker history (February 2–December 22), $0.32 versus $0.22 spread, double the base $0.10 adverse fill per side and $0.07 fee, earlier January dates, separate July–August provider and recorded December quotes. Charge full margin on all legs. Treat both-hit M1 cases as stops and report mixed-direction equity with common bid/ask marks. No deployment or live orders.
