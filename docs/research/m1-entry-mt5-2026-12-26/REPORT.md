# GoldLogic M1 · Entry quality on the MT5 gold feed

**Keep L21 as the benchmark for further testing. All 11 alternatives fell short of the study criteria.** The strongest improvement in consistency came from selecting a rule monthly. It cut the number of losing two-month periods from 61 to 45, but the typical advantage on the same dates was only $0.26. Every version lost money when the simulation required a stable quote for 150 ms before a 250 ms transmission. No orders were placed.

[Interactive comparison](index.html) · [Plan](PLAN.md) · [All results](summary.csv) · [Baseline trade breakdown](diagnostic/README.md)

## What $1,000 became

The first six rows cover the same 231 broker sessions from February 2 to December 22, 2026. All returns include modeled costs. The window rows restart each account at $1,000. The final three rows use separate simulations on 15 sessions of recorded quotes from December 4 through 24. The dates overlap, so the results cannot be added.

| Measure | L21 original | F04 sell breakouts only | F09 lower relative costs | WF1 monthly choice |
|---|---:|---:|---:|---:|
| Final balance | $1,323.84 | $1,319.98 | $1,242.46 | $1,261.01 |
| Maximum equity drawdown | 9.70% | 12.47% | 12.94% | 9.93% |
| Trades per session | 1.87 | 1.65 | 1.54 | 1.54 |
| Buys / sells | 191 / 241 | 112 / 270 | 168 / 187 | 147 / 208 |
| Peak simultaneous trades | 5 | 5 | 4 | 4 |
| Net with March 18–19 entries omitted | +$122.10 | +$119.07 | +$195.18 | +$209.74 |
| Median two-month balance | $1,014.82 | $1,015.01 | $996.73 | $1,022.03 |
| Best two-month balance | $1,194.57 | $1,219.00 | $1,299.01 | $1,201.83 |
| Losing two-month periods out of 189 | 61 | 62 | 103 | 45 |
| Recorded quotes at immediate submission | −$21.30 | −$24.94 | +$0.45 | +$0.45 |
| Recorded quotes with check and transmission | −$29.73 | −$19.80 | −$19.68 | −$19.68 |
| Same check with one fresh evaluation | −$39.34 | −$29.46 | −$19.68 | −$19.68 |

**The doubling goal remains unsupported.** None of the 12 versions reached $2,000 in any of the 210 one-month or 189 two-month starts per version. The highest two-month finish, F09 at $1,299.01, started October 16 and ended before December 16. F09 lost money more often than it gained over two months. The overlapping windows share trades and market conditions. Their frequencies are descriptive, not independent odds of future profit.

## What changed

- **Skipping early breakouts backfired.** L21's breakouts before 14:00 had lost $64.82 in the main sample. Removing them in F03 lowered overall net to $228.78, a drop of $95.06. Other trades can then qualify, daily stop limits can bind at different times and later positions can have different sizes. All ten fixed filters increased drawdown and reduced net versus L21.
- **Removing breakout buys helped on older data.** F04 kept regular buys and sells. It changed 2025 net from −$60.60 to +$19.78 on 80 usable sessions. With doubled fees and slippage, the same older sample lost $17.77. Only F01, F04 and F10 finished those earlier sessions positive at base costs. All three lost money on immediate December quotes.
- **The monthly rule reduced the number of losing periods.** WF1 chose the rule with the best weaker result across normal and stressed costs in the preceding 60 sessions, with at least 30 trades under each scenario. It reverted to L21 in August when none qualified with a positive score. It finished ahead of L21 on 96 matched two-month starts and behind on 93. It avoided 24 losses and introduced eight. The median paired difference of +$0.26 differs from subtracting two separately ranked medians.
- **The improvement had limits.** WF1 earned $62.83 less than L21 over the full history. Its worst two-month balance was $923.74 versus L21's $928.38. November alone contributed $164.72 of its $261.01 profit. On doubled slippage and fees WF1 net fell to $129.04 and drawdown rose to 11.08%. Omitting the two March dates kept the prior monthly schedule fixed.

## Why the small quote profit disappeared

F09 keeps regular entries and accepts breakouts only when $0.49 per ounce in estimated costs is at most 20% of the prior 14-bar average true range. It took 14 trades. December 4–15 earned $12.72, while December 16–24 lost $12.19 on a fresh account. The full period earned $0.45 with continuous sizing. WF1 chose F09 for December, so those identical quote results represent one set of trades.

With 250 ms of transmission alone F09 earned $1.12. When the model also required the bid and ask to remain unchanged at a check 150 ms after the initial decision, nine of 15 prepared requests failed the check. Six filled. Two skipped trades had earned $13.87 on December 4 and $18.05 on December 23 at immediate submission. The check therefore mattered more in this sample than the transmission time alone.

After reviewing those results, we tested **one retry** on a changed quote while flat. It recalculates the size and bracket at the price available at the check, repeats the full 150 ms check, then allows 250 ms in transit. Each of F09's nine refreshed requests failed the second check. No configuration made money in this additional experiment. The delays are scenarios, not measured broker latency.

## Scope and limits

- MT5 XAUUSD-STDc only. Offline Python replay using archived broker candles and 6,416,280 recorded ticks. The earlier 2025 and January 2026 samples contain 80 and 17 eligible sessions respectively. The monthly selector uses this earlier history for training. All periods have been examined before, including for the entry diagnostics. There is no untouched validation period.
- Orders can be long or short. New entries run from 09:00 through 18:59 broker time, with no opposite ticket while a position is open. Add only if each open trade has earned at least 0.25 times its initial risk after estimated exit costs. Up to ten positions and ten entries per day. Stop entering after three losing exits. Adaptive stop and target at entry, maximum 60-minute hold, flat by 19:30. No trailing changes in this study.
- Modeled 1:500 leverage and up to 0.50% **planned** risk per entry on the lower of equity and balance. Multiple trades can lose together. On immediate quotes six F09 losses exceeded 0.50%, with a worst loss of 0.548%. L21's highest combined planned exposure on candles was 2.46%. A stop cannot assure that a fill will occur at its trigger price.
- Candle spread $0.22 per ounce, adverse slippage $0.10 each way and $0.07 round-trip fee per ounce. Wider spreads and doubled slippage plus fees are separate tests. Quote simulations use recorded bid and ask prices. Delayed requests retain their original size, stop and target until arrival. Delays apply to entries. Simulated exits do not model additional network delay or a broker's actual fill decisions.
- The [MT5 Strategy Tester documentation](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes its forward periods and execution-delay simulation. These numbers are from the local research engine. No native MT5 test or account action was performed during this round.

**Next check.** Freeze L21 and WF1 for a comparison on fresh, previously unused MT5 quotes. Record quote changes, request timing and stop overruns before considering any increase in exposure. Keep real-money trading off.

## Audit files

[Monthly choices](choices.csv) · [Daily training returns](daily.csv) · [Monthly net](monthly.csv) · [Candle runs](candles.csv) · [Trade ledger](trades.csv) · [Matched windows](paired.csv) · [Window summary](window-summary.csv) · [Every restart](windows.csv) · [Direct replay checks](window-audit.csv)

[Quote runs](ticks.csv) · [Requests](requests.csv) · [Quote trades](tick-trades.csv) · [Retry results](refresh.csv) · [Retry requests](refresh-requests.csv) · [Retry trades](refresh-trades.csv)

To reproduce in the project with the private archives available, run the following with the existing Python environment.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_entry_diagnostic.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_entry.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_entry_refresh.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_m1_entry.py
```
