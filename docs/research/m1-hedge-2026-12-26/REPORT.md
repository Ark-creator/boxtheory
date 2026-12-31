# Gold M1 · 0.5% risk, four open positions and a two-sided hedge

**The strongest 0.5% base-cost result was +$82.54 with Round 19, a 3R target cap and one direction at a time.** Two or four allowed positions gave identical trades. At the higher spread this configuration lost $17.04. No tested configuration produced reliable profits across the cost checks.

[Experiment rules](PLAN.md) · [92 scenario results](comparison.csv) · [Paired trades](hedge-trades.csv) · [Profit-taking events](bank-events.csv)

## One direction at a time

Each simulation starts with $1,000 equivalent at 1:500 leverage. The broker M1 period covers 231 sessions from February 2 through December 22, 2026. Drawdown tracks equity with positions open. R refers to the initial quote-to-stop distance and targets can be shortened by nearby obstacles.

| Risk per trade | Target cap | Trades | Net after costs | Max equity drawdown | Doubled slippage and fees | Wider spread |
|---|---:|---:|---:|---:|---:|---:|
| 0.10% | 3R | 311 | +$16.65 | 2.91% | −$2.44 | −$3.14 |
| 0.50% | 2R | 314 | +$65.25 | 15.54% | −$35.85 | −$37.97 |
| 0.50% | 3R | 311 | +$82.54 | 14.37% | −$14.96 | −$17.04 |
| 2.00% | 3R | 311 | +$253.26 | 49.26% | −$131.43 | −$139.34 |

At 0.5%, each initial trade had a $5 budget before lot-step rounding. Four full budgets would be about $20. In practice only one extra ticket opened while another was active in each base-cost run. Peak planned risk reached about 1%. November alone contributed $110.36 to the 3R result. The other months combined lost $27.82. The 0.10% and 2% comparisons kept the original two-position limit.

## Equal-sized long and short positions

The simulation opens a buy and sell at the same time, mirroring the original stop and target distances. The opposite leg is a hedge without a separate entry signal. Each pair has a 30-minute lifetime. Up to two pairs can overlap. New trades consume their own risk budget and trading costs. Protective stops, targets and timeouts remain active. The original losing trade never gets a wider stop or more time.

At the first quote of each minute a two-candle reversal can close a profitable leg. The second candle must cross the midpoint of the preceding opposite-color body. The immediate version reopens the winner's side at the same quote. The fresh version requires a new two-candle swing favoring that direction. Replacements require a still-open losing mate and cannot exceed its size. The account stops new entries after eight openings or three losing exits in a day. Different exit paths therefore change the number of available signals.

| Target cap and response after banking | Tickets | Reopened | Net | Max equity drawdown |
|---|---:|---:|---:|---:|
| 2R · Leave the mate alone | 552 | 0 | −$186.06 | 19.71% |
| 2R · Reopen immediately | 592 | 68 | −$177.74 | 18.46% |
| 2R · Wait for a fresh swing | 567 | 31 | −$174.67 | 18.55% |
| 3R · Leave the mate alone | 548 | 0 | −$178.39 | 20.01% |
| 3R · Reopen immediately | 589 | 67 | −$141.62 | 15.61% |
| 3R · Wait for a fresh swing | 564 | 30 | −$162.01 | 17.89% |

At 3R with immediate replacement, 57 different pairs had a winner banked while its mate was negative. Those first wins totaled $45.77. The corresponding open losses totaled $97.92 at those moments. Of the 57 losing mates, 24 eventually closed positive. Only 22 complete sequences finished ahead. Waiting for a fresh swing yielded 24 positive sequences out of 58 with such a banking event. These counts exclude pairs without a qualifying first event. The P&L table includes every pair.

### One example from February 5

For pair 4 in the immediate 3R run, the sell closed at 17:36 broker time with $0.4644 profit. The open buy showed a $0.8858 loss. The new sell stopped out at 17:38 for a $4.9450 loss. The original buy recovered and earned $4.0248 at 17:41. The three trades together lost $0.4558.

## Checks and limits

- The alternative trigger, banking at half the planned risk in net profit, also lost money for both reopening rules at 2R and 3R. Changing which minute extreme came first did not reverse the conclusion. Both paths are synthetic. Recorded quotes covered eight overlapping December dates, with only five original directional entries and nine or ten tickets for the 3R swing reopens.
- The broker M1 model uses $0.22 spread per ounce, $0.10 adverse slippage per side and $0.07 round-trip fees. The wide case uses $0.32 spread. A one-ounce equal pair starts with an estimated $0.98 combined cost to open and close. Closing one leg transfers that result into balance while the other stays marked to market.
- The model charges full margin on both legs and assumes both orders fill. [MetaTrader's account and position rules](https://www.metatrader5.com/en/terminal/help/trading/general_concept) describe how broker account settings affect opposite positions and hedged margin. This replay does not verify any live account or simulate every execution failure.
- Only the one-direction tester has MT5 presets. The paired tests are Python research only. Run `python -B scripts/research/m1_hedge.py` with the project’s pinned data to reproduce the results. In the CSV files, use mode, trigger, target cap and scenario together with ticket or pair ID. Each scenario resets its account and identifiers. The ledgers cover paired base-cost and recorded-quote runs.
