# Gold M1 exposure test

**Keep E03Q at 4× as the consistency benchmark. Use E03Q at 4.8× only as a research candidate.** Raising exposure improved some historical profits. All 12 increases reduced the number of 42-session paths profitable at both costs in each of two batches. Every recorded-quote run lost money. None passed all eight research checks.

[Interactive comparison](index.html) · [Rules fixed before testing](PLAN.md) · [Checks](checks.csv) · [Quote replay](quotes/QUOTES.md) · [Jump losses](gaps/GAPS.md)

## Where profit increased

G15D4Q at 8× earned the most in the full standard-cost replay, $488.03 on $1,000. Its maximum historical equity drawdown was 7.56%. In the separate 2% adverse jump test, it lost as much as 16.31% of equity immediately. It earned only $33.12 when restarted in July, below its original $44.45 at 4×. The extra return depended on the period.

E03Q at 4.8× passed five of eight checks, the most of any increase. It raised standard-cost profit from $206.42 to $301.51 and higher-cost profit from $203.10 to $232.03. The median standard-cost outcome over 1,152 simulated 42-session paths fell from $1.82 to $1.22. On just 32 paths did it both earn more than the 4× control and experience a smaller drawdown at standard costs.

## All tested settings

Each row covers an offline replay of archived MT5 XAUUSD-STDc data. The first three numeric columns show the 231-session February 2–December 22, 2026 history. Drawdown measures decline from peak equity. The last two columns refer to separate 42-session simulations and an isolated jump against the portfolio. Amounts are US dollars after modeled costs.

| Strategy | Net, standard | Max drawdown, standard | Net, higher costs | Profitable at both costs / 1,152 | Worst loss on a 2% jump |
|---|---:|---:|---:|---:|---:|
| G15D4Q · 4× | +260.25 | 4.38% | +235.04 | 482 | 8.07% |
| G15D4Q · 4.8× | +314.10 | 6.14% | +228.81 | 469 | 9.72% |
| G15D4Q · 6× | +329.22 | 6.49% | +205.88 | 453 | 12.21% |
| G15D4Q · 8× | +488.03 | 7.56% | +303.03 | 431 | 16.31% |
| G15D4Q · C48 | +320.09 | 6.69% | +160.39 | 475 | 9.74% |
| E03Q · 4× | +206.42 | 5.72% | +203.10 | 514 | 8.07% |
| E03Q · 4.8× | +301.51 | 6.13% | +232.03 | 493 | 9.72% |
| E03Q · 6× | +378.09 | 6.87% | +273.32 | 470 | 12.19% |
| E03Q · 8× | +465.54 | 8.04% | +299.10 | 442 | 16.31% |
| E03Q · C48 | +342.71 | 6.85% | +181.01 | 478 | 9.73% |
| E02 · 4× | +356.48 | 4.95% | +199.85 | 482 | 8.09% |
| E02 · 4.8× | +249.15 | 6.30% | +176.08 | 469 | 9.72% |
| E02 · 6× | +320.32 | 6.95% | +253.97 | 456 | 12.20% |
| E02 · 8× | +347.90 | 6.79% | +255.05 | 426 | 16.35% |
| E02 · C48 | +397.80 | 6.62% | +231.23 | 445 | 9.73% |

G15D4Q sizes positions using candle confirmation and market conditions. E03Q adds reversal confirmation. E02 uses its existing sideways-market entry filter and original sizing. X48, X60 and X80 apply the original size reduction to a base ceiling of 4.8×, 6× or 8×. C48 applies the reduction to 8× and then caps the result at 4.8×. For example, at half size X48 allows 2.4× and C48 allows 4×. E02 was included because it led the preceding study’s standard-cost historical profit.

[Full accounts](history.csv) · [Trade ledger](trades.csv) · [Stop adjustments](stops.csv) · [Trade and size effects](effects.csv)

## Why the 4.8× result needs caution

- **Position size.** The E03Q median increased from 0.28 to 0.36 lots. Its median gross exposure rose from 0.99× to 1.19×. Only 48 of 374 fills used more than 4× exposure. The increased capacity still affected smaller trades because the strategy scales the ceiling down for weaker setups.
- **Trade selection.** At 4.8×, E03Q made 118 buys and 256 sells, averaging 1.62 trades per session. It shared 367 trades with the control. Larger or smaller positions on those trades contributed $57.75 of the $95.09 improvement. Seven extra fills and three missing fills contributed the remaining $37.34. Earlier positions affect how much risk and capital remain for later trades.
- **Period and spread.** The 4.8× version earned $294.63 through June at standard costs. A separate July restart earned $11.15 versus $5.49 at 4×. On that restart the 4.8× version underperformed 4× at all four neighboring standard spreads, one or two cents either side of $0.22. It lost $0.40 in the 80-session 2025 replay.
- **Short-term consistency.** Of 84 overlapping 42-session historical restarts, E03Q earned money at both cost levels in 37 at 4.8× and 36 at 4×. Only two of those periods fit back to back without overlap. At standard costs both versions had 43 profitable restarts.
- **Execution.** On 6,416,280 recorded quotes over 15 December sessions, E03Q’s standard-cost median loss across 64 variable delays rose from $18.11 to $21.83. The higher-cost median loss rose from $12.93 to $15.40. All 1,950 quote runs lost money. Every one of the 1,560 comparisons with an original strategy had higher drawdown.

[Historical restarts](window-summary.csv) · [Spread checks](spread.csv) · [Execution analysis](quotes/QUOTES.md) · [Paired comparisons](comparisons.csv)

## What held up under changing prices

Each batch includes 32 sequences drawn in five-session blocks and 16 pairs of nonoverlapping 21-session blocks. Each sequence is transformed into 12 conditions ranging from steady trends to random direction and jumps. We ran 576 new paths and repeated the preceding sizing study’s 576 primary paths. We verified the earlier price fingerprints and all 3,456 benchmark results. This mix differs from the preceding report’s combined sample. All strategies within this study used identical prices.

| E03Q exposure | New / 576 | Repeated / 576 | Both halves profitable at both costs / 1,152 | Standard median net | Worst simulated drawdown |
|---|---:|---:|---:|---:|---:|
| 4× | 267 | 247 | 188 | +1.82 | 8.63% |
| 4.8× | 256 | 237 | 174 | +1.22 | 10.24% |
| 6× | 240 | 230 | 176 | −0.07 | 11.21% |
| 8× | 225 | 217 | 155 | −1.71 | 12.35% |
| C48 | 245 | 233 | 173 | −0.44 | 11.58% |

A 42-session path counts as profitable only when both accounts finished above $1,000, one at each cost setting. The stricter test requires profit in both 21-session halves at each cost, with no reset halfway. E03Q at 4.8× gained 11 profitable paths and lost 32 versus 4×. The paths share historical inputs. The counts cannot estimate real-world odds.

**The $4,000 goal remains unsupported.** The highest balance with no open positions in any 42-session simulation was $1,431.30. The corresponding high for historical 42-session restarts was $1,128.44.

[Combined results](stability.csv) · [Market conditions](conditions.csv) · [New accounts](results.csv) · [Repeated accounts](previous-results.csv)

## Risk limits and verification

Every account started at $1,000 with modeled broker leverage of 1:500. Gross exposure is the total value of all open positions plus the proposed order, divided by the smaller of equity and balance at submission. We changed only that limit. The planned loss limits remained 3.5% per trade, 4% combined and 4% daily. Orders use one ounce per lot and round down to 0.01 lots. All entry, stop, target and trailing rules remained fixed.

Candle assumptions for spread, slippage per fill and round-trip fee per ounce were $0.22, $0.10 and $0.07 at standard costs, and $0.32, $0.20 and $0.14 at higher costs. Higher costs also change eligibility and position size. Quote tests retained recorded spreads. Changing delay schedules repeats the same 15 sessions. The [MetaTrader testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains why execution delays can change the fill price. The [NFA discussion of hypothetical results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) covers hindsight, liquidity and slippage limitations.

The [jump test](gaps/GAPS.md) moves the price against positions at each exposed minute open. It allows execution prices to move past stops. These immediate loss estimates are separate from historical drawdown. Both 6× and 8× breached the study’s 10% loss threshold on a 2% move in every strategy family.

E03Q at 4.8× passed the full-period profit and drawdown checks, July restart, rolling median and isolated jump test. It failed the recorded-quote profitability, all-condition median and paired profitability checks. The study provides no basis to raise exposure on a real account.

Verification covered 120 historical accounts, 2,520 historical restarts, 34,560 price-path accounts, 300 spread checks, 1,950 quote replays and 230,220 independent sizing checks. All 483 M1 automated tests passed. No eligible new demo sessions were available. The existing demo comparison stayed unchanged. No broker connection or orders were made.

To reproduce in the original workspace with the private archives, use the scripts beginning with `m1_qexposure_` under `scripts/research`. Run `history`, `markets`, `quotes` and `gaps` first, then `spread`, `effects`, `verify`, `recheck`, `stability`, `pairs` and `view`. The results package contains the dashboard, reports and tables. It excludes the raw private archive.
