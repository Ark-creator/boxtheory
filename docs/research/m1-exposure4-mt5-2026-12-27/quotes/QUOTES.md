# MT5 gold replay at up to 4% risk per trade

**P40 earned $68.25 under the main timing but lost money under all five other fixed settings.** Every profile had a negative median under both randomized timing tests. B02 and U04 matched on net profit, trade count and drawdown in all paired runs, so each row below describes either strategy. The same 15 recorded XAUUSD-STDc sessions from December 4–24, 2026 are reused throughout. They supply no independent evidence of future profitability.

Each replay starts at $1,000 with modeled leverage of 1:500. The three limits below are percentages for one ticket, the combined open book and the projected daily loss at submission. Adaptive sizing can reduce the actual order. S40 increases only the highest risk tier. All dollar results are net of modeled costs.

| Profile | Limits | Main trades | Main net | Main drawdown | Fast | Slow | Higher costs | Recheck | Instant |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P20 | 2 / 3 / 3 | 17 | −46.82 | 8.47% | −60.44 | −87.16 | −53.49 | −48.87 | −63.08 |
| A40 | 2 / 4 / 3 | 17 | −46.82 | 8.47% | −60.44 | −87.16 | −53.49 | −48.87 | −63.08 |
| D40 | 2 / 4 / 4 | 17 | −46.82 | 8.47% | −60.44 | −87.16 | −53.49 | −48.87 | −63.08 |
| P25 | 2.5 / 4 / 4 | 17 | −58.76 | 10.49% | −75.42 | −107.96 | −66.68 | −60.80 | −78.45 |
| P30 | 3 / 4 / 4 | 17 | −70.66 | 12.46% | −45.03 | −128.34 | −110.27 | −72.67 | −83.28 |
| P35 | 3.5 / 4 / 4 | 12 | +50.91 | 10.79% | −35.90 | −116.18 | −127.84 | −84.30 | −38.61 |
| P40 | 4 / 4 / 4 | 11 | +68.25 | 12.24% | −31.54 | −131.94 | −8.32 | −95.94 | −34.68 |
| S40 | 4 / 4 / 4 | 15 | −92.36 | 13.68% | −75.95 | −118.93 | −97.35 | −48.87 | −79.37 |

The main, fast and slow tests wait 150, 50 and 300 ms respectively before checking prices, then model 250 ms of transit. Higher costs double slippage and fees under main timing. Recheck adds 150 ms before dispatching a refreshed request. Instant removes both delays.

## Why the main result flipped

Under P40 the +1% profit pause blocked two later trades on December 8 and three on December 22. The daily floor blocked one on December 24. Avoiding both December 8 losses changed the next trade's risk tier. The December 14 winner earned $108.61 at 4% versus $13.38 at P20's reduced 0.5% tier. The [entry comparison](entry_changes.csv) shows these changes.

Skipping entries one session at a time while retaining the entire price history and recalculating the account left P40 profitable in 12 of 15 replays. Skipping December 8 produced −$10.30, skipping December 14 produced −$37.08 and skipping December 23 produced −$5.40. Several sessions had no entries, so their omission repeated the main result.

## Timing sensitivity

The same 64 schedules apply across profiles. Each minute gets independent integer delays of 50–300 ms for the check and 100–500 ms for transit, using seed 20261229. The extra check repeats each schedule with an additional 150 ms on refreshed orders. The counts below measure sensitivity to these assumptions. The delays are hypothetical and the market path is fixed.

| Profile | Positive / 64 | Median net | Worst net | Worst drawdown | Extra positive / 64 | Extra median net | Extra worst drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| P20 | 2 | −51.10 | −95.80 | 10.80% | 5 | −48.92 | 10.35% |
| A40 | 2 | −51.10 | −95.80 | 10.80% | 6 | −48.92 | 10.35% |
| D40 | 2 | −47.96 | −95.80 | 10.80% | 5 | −50.77 | 11.31% |
| P25 | 5 | −59.84 | −118.49 | 13.32% | 7 | −56.17 | 12.77% |
| P30 | 7 | −70.47 | −139.79 | 14.92% | 10 | −58.04 | 15.13% |
| P35 | 25 | −23.07 | −104.20 | 14.17% | 14 | −40.68 | 15.60% |
| P40 | 25 | −16.81 | −118.49 | 16.02% | 15 | −37.79 | 17.58% |
| S40 | 5 | −93.36 | −127.71 | 15.57% | 7 | −73.13 | 15.54% |

P40 beat P20 on net in 55 of 64 schedules. None had lower drawdown. With the extra check, P40 beat P20 in 26 of 64 runs and lost as much as $132.31.

## Breaches of the 4% budget

- The main P40 short on December 16 had planned risk of 3.997% and 3.973% at fill. The stop at 3628.78 executed at 3628.97 including modeled slippage. The loss was $44.52, or 4.044% of the sizing balance.
- P40 had at least one fill with stop risk above 4% in 12 of 64 randomized runs and at least one realized ticket loss above 4% in 40 of 64. The extra check produced 14 and 21 such runs, respectively.
- The largest realized ticket loss by percentage occurred on December 14 under P40 with the extra check in schedule 2. Risk rose from 3.998% at submission to 4.023% at fill. The stop at 3687.59 executed at 3687.92 for a $41.99 loss, or 4.214%. The largest combined exposure at fill across profiles was 4.113% under S40.

All 2,384 replays checked sizing from the decision quote, frozen lots and brackets, dispatch timing and account reconciliation. All 298 P20 results matched the archived frontier study. [Overruns](overruns.csv) lists an event when ticket or combined risk at fill, a closed ticket loss or cumulative realized loss since the session opened exceeds 4%. Fill risk uses original stops, modeled exit slippage and fees. Session losses use the session opening balance. Equity drawdown separately measures the decline from peak equity including open positions.

[Fixed settings](fixed.csv) · [Schedule summary](summary.csv) · [Delays](delay.csv) · [Omissions](omissions.csv) · [Main trades](trades.csv) · [Main requests](requests.csv)
