# S06 execution and market tests | Analysis plan

Keep S06, the daily profit pause, unchanged as the benchmark. Run on existing MT5 XAUUSD-STDc archives only, with a fresh $1,000 at 1:500 modeled leverage. Preserve the 0.5% to 2% sizing ladder, 3% daily and combined planned risk limits, retest rule and original exits. Use only information available by the time of each decision. No broker access, live settings or traded orders.

## Market rules

Apply each rule to the same original S06 signal stream on both sides before account checks. Every indicator ends before the proposed entry minute.

| Code | Requirement |
|---|---|
| S06 | All existing signals. |
| F01 | Base round-trip friction of $0.49 per ounce is at most 25% of the signal ATR. Keep this reference fixed under stressed costs. |
| F02 | Absolute 30-minute close change divided by the sum of absolute close changes is at least 0.15. |
| F03 | Mean true range over the last 14 minutes is at most 1.5 times that over the preceding 60. |
| F04 | Last completed candle range is less than 1.5 times the signal ATR. |
| F05 | Last completed minute's quote count is at least the preceding 30-minute median. |
| F06 | The most recent completed M30 candle agrees with direction. |
| F07 | Distance already traveled beyond the 25-minute moving average in the proposed direction is at most 3 ATR. The average excludes the signal candle. |
| F08 | F01 and F02. |
| F09 | F03 and F07. |
| F10 | F01, F02, F03 and F07. |

For selection use February 2 through June 30 only. To qualify, a filter must retain at least 70% of S06 trades, earn positive net with base and doubled fees and slippage, keep both equity drawdowns below 20%, and win at least half of all five-session starts. Rank qualifying filters by count of profitable five-session starts, then stressed net and base net. Fall back to S06 if none qualify. Freeze the choice before scoring July 1 through December 22. These dates have informed earlier research. Report all filters and 5, 10 and 20-session starts with flat periods in the denominator.

## Execution rules

For a changed quote at the scheduled check, the S06 logic allows at most one fully repriced request while flat. Every policy preserves that restriction. Any change on a requested second check cancels the order. Once submitted, quantity and bracket stay fixed through transit. The latest observed quote at or before arrival sets the fill subject to the original simulated margin and bracket checks. The policies bound changes in both bid and ask.

| Policy | Rule |
|---|---|
| E0 | S06. Refresh up to the smaller of $0.10 or 5% of ATR. |
| E1 | Cancel every changed quote. |
| E2 | Primary alternative. Apply E0 only if the entry quote has improved or stayed equal. |
| E3 | Halve both E0 tolerance limits. |
| E4 | Double both E0 tolerance limits. |

Use a 150 ms pre-send price check and 250 ms transmission for the main replay. Also test immediate fills, 150 ms additional recheck on refreshed requests, doubled fees and slippage, and all combinations of 0, 50, 150 and 300 ms checks and 0, 100, 250 and 500 ms transmission. Evaluate the first eight and last seven sessions separately at the main timing. Do not select settings on these 15 December sessions. Decompose S06 changes by matching entry minute and side.

## Interpretation

A research pass requires positive base, higher-cost, wider-spread, July restart and March 18–19 omission net, below 20% full-period equity drawdown at base and doubled fees and slippage, and more winning than losing weeks. Require more profitable later five-session starts than S06 for a changed market rule, with a majority at 5, 10 and 20 sessions. For quotes require positive immediate, main, recheck, stressed and both subperiod nets, at least 20 main fills, and at least 12 of 16 positive timing scenarios. Repeated timing tests use the same quotes and provide no new independent observations. Independent forward evidence is still required even if all thresholds pass.
