# GoldLogic M1 execution study on XAUUSD-STDc

## Protocol

Compare two unchanged controls and ten changes to Momentum 09 on MT5 only. Keep $1,000 starting balance, 1:500 modeled margin, at most 0.50% planned risk per ticket, ten simultaneous positions and ten entries per day. Stop adding after three realized losing exits. Retain at most one entry per minute, no re-entry during an exit minute, a 60-minute maximum hold and the 19:30 broker cutoff. The target cap is 4R before shortening it for resistance or support. R is the initial price distance to the stop. The daily stop and the ticket budget cannot bound gaps through a stop.

Trial 07 uses regular signals. Momentum 09 adds confirmed 30-minute channel breakouts and requires every existing ticket to face the proposed direction and show at least half of its own planned risk in net profit. Regular signals take priority. Each row below starts from Momentum 09.

| ID | Hypothesis and rule |
|---|---|
| E01 | Wait one completed minute after a confirmed breakout. Its price must retest the broken level within 0.25 ATR, then close beyond it. Recheck trend and rebuild the brackets at that point. |
| E02 | On breakout signals from flat, place a simulated limit at least 0.20 or 0.10 ATR better than the executable quote, whichever is greater. |
| E03 | Apply E02 to all entries from flat. Both limit trials retain normal market adds. Require the executable quote to cross the price by 0.01 after submission and before second 10. Use the limit price without improvement, retain exit slippage and the fee. |
| E04 | Accept only spreads no wider than the median spread over the prior completed minute. Retain the 12% of stop distance ceiling. |
| E05 | If the first bracket fails, wait for the first valid quote before second 10. Never retry a portfolio veto. |
| E06 | If the most recent completed candle spans at least 1.5 ATR, pad the structural stop by 0.15 ATR and reduce the target cap to 3R. Size down using the new stop. |
| E07 | Ratchet a one-risk trailing stop at subsequent minute opens once the move reaches 1R, subject to the minimum broker distance. |
| E08 | Test only 09:00 to 13:59 on the broker clock as a proxy for earlier London activity. |
| E09 | Test only 14:00 to 18:59 on the broker clock as a proxy for later New York activity. |
| E10 | Combine E01, E04, E05 and E06. Take the first quote satisfying both spread and bracket checks. |

Use unshifted broker labels. The time filters are fixed bands, without a verified UTC offset or daylight-saving conversion. Use a 14-bar ATR on fully closed M1 bars. Simulate $0.10 adverse movement per market fill and $0.07 round trip per ounce. Repeat with both costs doubled. Test decision offsets of 0, 250, 500 and 1,000 milliseconds from the minute boundary, using the first available quote at or after the offset. This measures sensitivity to entry timing. Test order processing latency separately in MT5 where possible.

Compare December 4–15 with December 16–24, 2026 on recorded ticks. Reset to $1,000 at each split. Also report a continuous run across all 15 sessions. The later ticks were newly collected but some corresponding minute candles were previously used. Treat this as a chronological check, not an independent forward test. Keep all settings fixed across dates.

Use the original 231 broker sessions from February 2 through December 22 for cases representable with minute candles. Compare a fixed spread of 0.22, wider 0.32, doubled market fill costs, and separate February–June and July–December runs. Recheck fresh one- and two-month starts on the base model. Do not infer quote sequences or passive fills from candles.

## Decision

Keep the earlier promotion tests of higher full net than Trial 07, at least 100 trades including buys and sells, positive early and later net, positive wide and doubled-cost net and positive median two-month net. Require maximum full-run equity drawdown below 10% and positive net in each tick split across every tested decision offset at normal costs. Missing evidence leaves a test unqualified. Even a pass requires validation with native broker execution and separate prospective demo observation before any consideration of live trading.
