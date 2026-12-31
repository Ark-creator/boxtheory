# Gold M1 | Limiting gross exposure at order time

**Exploratory follow-up.** We chose these caps after the [gap test](../gaps/GAPS.md) showed that an abrupt move could exhaust the simulated accounts. These are additional tests on reused MT5 archives. Neither cap established consistent profits under changing execution times.

The P40 limits remain 4% per ticket, 4% across open positions and 4% for the daily loss budget. All accounts start with $1,000 and use 1:500 modeled margin. After scaling risk tiers and applying U04’s pullback reduction, the engine limits total lots to 10 or 20 times the smaller of balance and equity divided by the submission ask. It subtracts existing lots and rounds new lots down to 0.01. Quantities stay fixed in transit. Smaller orders can change which later signals fit the risk budget.

## Continuous candle replays

Net profits include modeled costs. Drawdown is peak-to-trough equity drawdown in the base replay. Each other column starts a separate account. The earlier archive covers 80 eligible 2025 sessions. The 2026 base and higher-cost runs cover 231 sessions from February 2 to December 22. The July restart covers 125 sessions.

| Model | Cap | Base trades | Base net | Base drawdown | 2025 net | July restart net | Higher costs net |
|---|---:|---:|---:|---:|---:|---:|---:|
| B02-P40 | None | 223 | $3,794.13 | 15.66% | $171.88 | $1,734.73 | $2,353.00 |
| B02-P40 | 10× | 261 | $1,484.40 | 11.45% | $21.40 | $526.76 | $735.99 |
| B02-P40 | 20× | 245 | $2,817.48 | 14.68% | $183.43 | $1,266.57 | $1,867.14 |
| U04-P40 | None | 224 | $3,845.19 | 14.76% | $68.01 | $1,734.73 | $2,269.59 |
| U04-P40 | 10× | 261 | $1,484.39 | 11.45% | $19.33 | $526.76 | $736.88 |
| U04-P40 | 20× | 245 | $2,835.98 | 14.26% | $163.37 | $1,266.57 | $1,781.85 |

## Recorded quotes and sudden moves

Both models produced the same net results on 15 recorded quote days at each setting. The fast, main and slow checks use 50, 150 and 300 ms before dispatch with 250 ms transit. The last two columns show a separate 2% adverse bid jump at each exposed minute’s open in the 2026 base replay. Each jump starts from that minute’s actual simulated positions and measures the immediate loss relative to pre-jump equity.

| Cap | Fast net | Main net | Slow net | B02 worst gap loss | U04 worst gap loss |
|---|---:|---:|---:|---:|---:|
| None | −$31.54 | +$68.25 | −$131.94 | 160.51% | 124.11% |
| 10× | −$28.32 | −$29.01 | −$79.92 | 20.31% | 20.31% |
| 20× | −$11.49 | +$32.68 | −$118.00 | 40.92% | 40.92% |

The uncapped shocks exhausted modeled equity at 25 B02 minute opens and 24 U04 minute opens. With either cap no tested shock reached the diagnostic threshold of 20% of held margin. The largest capped shocks still removed about one fifth or two fifths of equity. Exposure can drift higher after dispatch as prices and equity change. These independent shocks measure sensitivity only. Values above 100% signal potential exhaustion, without estimating what a broker would liquidate or how often such gaps occur.

[Replay results](results.csv) · [Gap results](gaps.csv) · [Original study plan](../PLAN.md)

Run `scripts/research/m1_exposure4_limited.py` with the private archives and primary study outputs. Embedded tests check both trade directions, existing quantities, delayed fills, P40 tiers and U04’s volatility boundary. All 14 uncapped comparisons and both uncapped gap summaries matched the corresponding primary results on the reported metrics.
