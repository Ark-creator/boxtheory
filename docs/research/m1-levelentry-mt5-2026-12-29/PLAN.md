# Entry selection for the MT5 gold scalper

Set these rules before scoring any of the six tests. Use the archived XAUUSD-STDc M1 strategy and completed candles only. Preserve the parent signal, order timing, P35 sizing rules, stops, targets, exit policy and trade limits. Start each account at $1,000 equivalent, 1:500 leverage, maximum planned loss 3.5% for one order and 4% combined and daily. Actual exposure and later orders can change as account histories diverge.

## Frozen comparisons

Use E03Q (4×) and UE48 (4.8× maximum, adaptive exits) as parents. Retain original U04 as a high-exposure benchmark. LE05 versus E03Q is the primary test. LE06 applies the identical filter to UE48. The four single filters on E03Q are diagnostics. Do not select settings from December quotes, synthetic results or July restarts.

For each proposal, define support and resistance as the lowest low and highest high of the 30 completed minutes immediately before a five-minute test interval. The test interval consists of the five most recent completed M1 candles. Measure distances in the existing setup ATR. Use mirrored rules for sells. For the first three filters, require the last completed candle to close in the trade direction and back on the intended side of the level by at least 0.10 ATR. Skip two-sided conflicting events.

- **LE01** looks for a wick at least 0.05 ATR through the level, with both open and close back on the original side in that candle. This price pattern is a proxy for a possible liquidity sweep. The archive cannot show the orders that caused it.
- **LE02** looks for at least one prior close at least 0.05 ATR beyond the level during the first four test candles and a subsequent close back through it.
- **LE03** looks for a test within 0.20 ATR of the level, a rejection wick at least 0.25 ATR long and a close back on the original side.
- **LE04** uses broker-clock blocks 09:00–11:59, 12:00–14:59 and 15:00–18:59. At each block's start fix the preceding 60-minute range. Trade in the direction of a close beyond its high or low. Inside the range require price in the trade's half, a matching last candle and a matching M5 or M15 body.
- **LE05 and LE06** veto a recent opposing sweep, failed break or rejection still holding against the trade. Otherwise require a confirmed favorable pattern or the LE04 session condition. No loosening of the parent's filters.

## Evaluation

Compare the same prices and both cost assumptions across the 80-session 2025 archive, 106 sessions before July 2026, a separate 125-session July restart and the full 231 sessions. Check 84 overlapping historical 42-session restarts, plus spreads within two cents of each center. Count active days and report zero-trade periods separately. Any zero profit counts as a failure in the positive-profit tests.

Generate 576 new paired 42-session paths from 48 historical block sequences across 12 conditions, with fresh draws 344000 and 345000 onward. Check identical prices by fingerprint, early decisions by cutting off later data, and ensure all paths have 42 eligible sessions. Repeat the 15-session recorded bid/ask replay at fixed timing and across 64 shared delay schedules per cost. Measure losses on separate sudden adverse moves. Verify whether independent MT5 demo captures are available. Do not connect to a broker.

For each test compare to its own parent. Require positive net and an improvement at both costs in full history and in the July restart, nonnegative 2025 net at both costs, no worse full standard-cost equity drawdown, more paths profitable at both costs, positive median at both costs, no worse worst-case simulated drawdown, positive median recorded-quote profit at both costs, and loss at most 10% in a 2% adverse jump. These nine research checks do not establish suitability for live trading. Record $4,000 flat-balance hits separately.
