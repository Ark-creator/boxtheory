# Did switching between F120 and A120 help?

**Neither new switch earned enough to replace its benchmarks.** On $1,000, M12 earned $15.32 over 231 sessions and M48 earned $215.02. Both lost on the July restart when costs rose and on every recorded quote replay. The strongest clue came from removing the extra trend trades. That lifted M12's standard-cost historical profit to $431.96, still below J18's $621.94.

[Interactive comparison](index.html) · [Rules fixed before testing](PLAN.md) · [Eight checks](checks.csv) · [Quote replay](quotes/QUOTES.md) · [Jump tests](gaps/GAPS.md)

## What changed

M12 and M48 use the same entry conditions. They can raise exposure on a confirmed swing, use A120 sizing on other entries, limit exposure to 2× in adverse conditions and tighten trailing stops differently for each type of trade. They also add new M1 breakouts in the H1 and H4 trend with M5 and M15 confirmation. The main difference is the maximum gross position value at submission. M12 allows up to 12 times the smaller of balance and equity, and M48 caps it at 4.8 times. F120 always allows up to 12 times, A120 varies that ceiling, and J18 caps it at four times.

All simulations use saved MT5 XAUUSD-STDc data, $1,000 initial capital and modeled 1:500 leverage. Results are hypothetical US dollars after costs. Maximum planned risk was 3.5% per order, 4% combined and 4% per day. Sudden jumps can exceed those budgets. The Python replay used one ounce per lot in increments of 0.01. Standard spread, adverse adjustment per fill and round-trip fee per ounce were $0.22, $0.10 and $0.07. The higher-cost assumptions were $0.32, $0.20 and $0.14.

## Matched historical accounts

The full period ran from February 2 to December 22, 2026. The July restart began at $1,000 on July 1 and covered the last 125 sessions. The December bid and ask replay is separate. These periods overlap, and the earlier strategy research had already used these prices. Drawdown is the largest percentage drop from a prior equity peak.

| Strategy | Trades | Full net | Drawdown | Full net at higher costs | July net | July at higher costs | Recorded quotes |
|---|---:|---:|---:|---:|---:|---:|---:|
| F120 | 266 | +$2,424.68 | 11.57% | +$916.46 | +$894.34 | +$386.99 | −$21.77 |
| A120 | 353 | +$1,027.80 | 8.87% | +$552.93 | +$141.23 | +$14.37 | −$45.56 |
| J18 | 325 | +$621.94 | 7.03% | +$400.49 | +$189.77 | +$67.16 | −$9.62 |
| M12 | 437 | +$15.32 | 12.26% | +$164.73 | +$52.01 | −$74.18 | −$49.36 |
| M48 | 413 | +$215.02 | 8.59% | +$101.12 | +$22.71 | −$30.04 | −$18.04 |
| D1, M12 without extra breakouts | 371 | +$431.96 | 10.17% | +$235.42 | +$360.24 | +$84.99 | −$33.61 |
| D2, M12 without F120 sizing | 431 | +$81.43 | 12.51% | +$131.34 | +$16.28 | −$74.18 | −$49.36 |
| D3, M12 with J18 exits | 418 | +$70.67 | 9.73% | +$39.57 | +$9.89 | −$66.16 | −$49.93 |

All figures except the two higher-cost columns use standard costs. Changing costs can change whether trades qualify, how large they are, and whether later drawdown protection is active. This explains how an account can sometimes finish ahead with worse assumed execution. It does not imply the extra cost is beneficial.

[History, including the earlier 2025 and 2026 replays](history.csv) · [Trades](trades.csv) · [Contributions](contributions.csv) · [Trailing stops](stops.csv)

## Why the switch fell short

- **Extra entries.** At standard costs, 41 of M12's 125 added breakouts won. They lost $120.93 in aggregate. Removing the entries improved full net by $416.64. The remaining $295.71 reflects changes to other positions and sizes. M48 won 36 of 125 added breakouts and lost $126.73 on them.
- **Exposure.** M12 made 437 trades. It entered 411 under the 2× limit, and actual gross exposure exceeded 4× on just 21. The protection rule took priority on 402 fills. M48 faced different losses, hit the same protection rule on 177 fills and exceeded 4× on 160. The higher maximum did not translate to consistently larger winning orders.
- **Exits.** Restoring J18's trailing logic in D3 improved standard-cost full net by $55.35 but reduced higher-cost full net by $125.16. No exit change fixed the added entries.
- **Execution.** All 130 timing and cost combinations on the recorded quotes lost money for each primary strategy. At standard costs M12 never used the swing route. M48's one swing winner repeated across the timing tests. The same December 22 sell cannot establish that the switch recognized favorable market conditions reliably.

A separate adverse 2% jump against the observed holdings could cost up to 24.15% of equity for M12, 9.70% for M48, 24.43% for F120, 24.76% for A120 or 8.10% for J18. These are isolated sensitivities, separate from the historical drawdowns above.

## One to two months

The 84 overlapping 42-session restarts share 41 days with the next account. Only two sample windows are disjoint. All 84 were profitable for F120 at both cost settings. With M12 only 39 were profitable at standard costs, falling to 9 at higher costs. M48 won 31 and 21 respectively. For D1 those counts were 67 and 40. Only six M12 accounts and eight M48 accounts made a profit in both 21-session halves at standard costs.

[Restarts](windows.csv) · [Restart summary](window-summary.csv)

## What happened on the new simulated prices?

We drew 32 sequences of short blocks and 16 pairs of 21-session blocks. We transformed each of these 48 sequences in 12 ways, including directional pressure, reversals, quiet periods, rapid oscillations and abrupt jumps. The resulting 576 price histories were distinct from the earlier F120/A120 tests. They reuse the archived MT5 price changes. The simulated accounts are correlated and the percentages do not estimate future probabilities.

The table counts each 42-session price history once per strategy at each cost setting. The third column requires the same path to end profitably at both costs. Drawdown is the worst observation across both settings.

| Model | Profitable at standard costs | Profitable at both costs | Standard median net | Higher-cost median net | Worst drawdown |
|---|---:|---:|---:|---:|---:|
| F120 | 269/576 | 185/576 | −$11.18 | −$42.39 | 41.77% |
| A120 | 220/576 | 145/576 | −$20.73 | −$24.55 | 14.12% |
| J18 | 283/576 | 214/576 | −$2.17 | −$18.58 | 21.85% |
| M12 | 171/576 | 93/576 | −$34.96 | −$36.34 | 17.16% |
| M48 | 180/576 | 111/576 | −$28.11 | −$34.28 | 12.96% |
| D1 | 214/576 | 136/576 | −$22.78 | −$22.17 | 17.92% |
| D2 | 165/576 | 87/576 | −$37.87 | −$36.95 | 17.16% |
| D3 | 167/576 | 83/576 | −$37.14 | −$39.50 | 17.97% |

**M12 passed zero of eight checks. M48 passed one, the 2% jump test.** Neither switch had a positive median at both costs in any of the twelve conditions in either design. Both had a negative July restart at higher costs and worst full-period drawdowns above 10% at higher costs. They also missed the historical net, rolling, quote and paired comparisons.

The added trend entries were particularly unhelpful in longer stretches of prices. Removing them from M12 improved net on 144 of the 192 long-block paths at standard costs and 143 at higher costs. Both switches had just 42 profitable long-block paths at standard costs. J18 had 90. The more active trailing stops helped more often in the short-block tests than the long-block tests.

Across all 9,216 simulated accounts, the largest balance observed with positions closed was $1,861.34. None doubled or quadrupled. J18 had the most paths profitable at both costs in this comparison, yet it lost money at the median. Retain it as a benchmark. Neither the new strategies nor the removal tests establish a reliable route to the target.

[Price manifests](prices.csv) · [Simulation results](results.csv) · [Condition summaries](summary.csv) · [Market coverage](coverage.csv) · [Paired comparisons](paired.csv)

## Follow-up on entries

After seeing the initial losses, we tested one more way to enter. Wait up to ten minutes for the first candle that touches the broken level. Require it to close back beyond the level, in the breakout direction, with M5, M15 and the H1/H4 trend aligned. An existing original proposal still takes priority. Rebuild stops and obstacles using only candles available at the later decision. All other rules stay unchanged. This is exploratory. The new retest rule did not receive a separate simulated path or jump test.

| Limit and entry | Full net | Drawdown | Full higher cost | July net | July higher cost | Main quote net |
|---|---:|---:|---:|---:|---:|---:|
| 12× immediate | +$15.32 | 12.26% | +$164.73 | +$52.01 | −$74.18 | −$49.36 |
| 12× retest | +$510.79 | 9.53% | +$320.07 | +$253.38 | +$63.54 | −$33.61 |
| 12× skip | +$431.96 | 10.17% | +$235.42 | +$360.24 | +$84.99 | −$33.61 |
| 4.8× immediate | +$215.02 | 8.59% | +$101.12 | +$22.71 | −$30.04 | −$18.04 |
| 4.8× retest | +$479.73 | 7.25% | +$265.75 | +$87.22 | +$20.05 | −$16.48 |
| 4.8× skip | +$534.31 | 7.50% | +$282.07 | +$111.13 | +$43.64 | −$16.48 |

“Skip” removes only this study's new entries. The earlier signal stream remains intact. The 12× skip account is D1. It earned more than immediate M12 on 83 of the 84 historical restarts at standard costs and 76 at higher costs. The retest beat immediate entry on full and July net at both costs and sizes, but skipping did better than retesting on all four July comparisons. At standard costs the added retest trades themselves lost $6.48 at 12× and $47.91 at 4.8× over the full period. No new retest filled on the recorded quotes. The retest and skip results there therefore agree.

[828 follow-up replays](retest.csv) · [Follow-up summary](retest-summary.csv)

## Validation and limits

We used 6,416,280 recorded bid and ask quotes from December 4 through December 24, 2026. The main timing allows 150 ms of checks and 250 ms in transit. We also paired 64 variable delays per cost and strategy. The spread comes from the quotes. Higher costs double the slippage and fee. [MetaTrader's testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains why delay can change the execution price. The quote histories are short and repeated. Real trades can differ due to liquidity and slippage, as [NFA explains for hypothetical performance](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9).

An audit found that the existing signal system marked some unused minutes as eligible for a larger order. We removed this legacy flag on every new breakout minute, preserved it for original signals, discarded the initial results and reran the tests. The first 21 sessions of selected simulated paths were also replayed without the later candles to check that earlier decisions did not change. All three prior controls matched historical, rolling and quote results.

No new demo data entered the study. No broker connection or order was made. The existing forward comparison remains unchanged. The historical results do not support moving the new rules to real money.

To reproduce with the workspace's private archives, use the project's Python research environment. Run the scripts beginning with `scripts/research/m1_faswitch_` in order of suffix `history.py`, `markets.py`, `quotes.py`, `gaps.py`, `retest.py`, `verify.py` and `view.py`. The downloadable package includes the tables and offline dashboard. The private price archives stay in the workspace.
