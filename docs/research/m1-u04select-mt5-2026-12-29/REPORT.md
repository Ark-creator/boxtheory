# Can U04 improve the midday gold strategies?

**Keep E03Q with the midday break as the reference for demo research.** The switch to U04 increased historical profit and drawdown. The profit advantage did not hold across the simulated price paths and the recorded MT5 quotes. There is no support here for deploying these changes with real money.

[Interactive comparison](index.html) · [Original plan](PLAN.md) · [Follow-up plan](guard/PLAN.md) · [Recorded quotes](quotes/QUOTES.md) · [Scenario results](SCENARIOS.md) · [Gap stress tests](gaps/GAPS.md)

## What changed

All accounts started with $1,000 equivalent and modeled 1:500 leverage on archived MT5 XAUUSD-STDc. Entries were allowed 09:00–11:59 and 15:00–18:59, broker time. Open positions kept their exit rules through the break. The E group retained E03Q's 4× gross exposure ceiling and the U group retained UE48's 4.8× ceiling. Planned stop budgets were at most 3.5% per order, 4% combined and 4% per day. Actual loss can exceed those budgets.

U04's original strong flag was available before entry. It requires trend agreement, matching completed M5, M15 and M30 candles, and a directional M1 body at least half an ATR. We independently reconstructed the flag from archived candles. Of 895 eligible proposals in 2026, 357 qualified. There were 329 sells and only 28 buys.

- **Only** admits just the flagged signals and retains the parent's normal rules.
- **Fixed** gives flagged trades U04 eligibility and fixed exits, keeping the parent's sizing.
- **Switch** uses U04 eligibility, fixed exits and sizing for flagged trades when drawdown is below 2%. The normal parent handles other setups.
- **Cap** applies U04 to all setups subject to the existing gross ceiling. The earlier uncapped U04 was excluded from these comparisons.

## Results over February 2 to December 22, 2026

These figures cover 231 trading sessions. All profits are in US dollars after modeled trading costs. The drawdown column measures the largest decline from peak equity at standard costs. The last column counts fresh $1,000 accounts that earned a profit at both costs over 84 overlapping 42-session periods starting in July or later. Only two such periods fit consecutively without overlap.

| Model | Trades | Net, standard | Net, higher costs | Max drawdown | Profitable restarts / 84 |
|---|---:|---:|---:|---:|---:|
| E03Q | 296 | +289.88 | +228.51 | 3.75% | 53 |
| EOnly | 84 | +243.02 | +201.00 | 4.76% | 42 |
| EFixed | 300 | +275.78 | +198.71 | 5.79% | 46 |
| ESwitch | 285 | +388.39 | +344.85 | 8.02% | 68 |
| ECap | 273 | +469.11 | +297.89 | 12.89% | 58 |
| UE48 | 292 | +367.15 | +250.79 | 5.10% | 36 |
| UOnly | 84 | +272.00 | +180.55 | 4.86% | 41 |
| UFixed | 295 | +338.11 | +239.65 | 5.08% | 41 |
| USwitch | 288 | +412.33 | +402.83 | 9.71% | 47 |
| UCap | 262 | +531.67 | +319.56 | 15.86% | 67 |

The highest historical profit came from UCap. It lost $26.59 on the 80-session 2025 replay at higher costs. ESwitch earned $4.49 and $0.11 on that replay, compared with E03Q's $12.18 and $3.73. Starting afresh in July, ESwitch earned $107.45 and $91.20 versus E03Q's $55.71 and $45.66.

[Historical accounts](history.csv) · [Trade ledger](trades.csv) · [Stop changes](stops.csv) · [Restarts](window-summary.csv) · [Nearby spreads](spread.csv)

## Where the extra $98.51 came from

ESwitch and E03Q shared 277 entries at the same minute, side and price. We split changes in dollars into changes in lots and changes in net profit per lot, using the average of the two accounts for the other factor. This is an accounting breakdown of two completed runs.

| Effect on ESwitch relative to E03Q | Net change |
|---|---:|
| Position sizes on shared trades, including compounding | +$108.61 |
| Exit changes on shared trades | −$64.37 |
| Eight additional trades | +$82.91 |
| Nineteen missed trades | −$28.64 |

Of 60 trades switched to U04, 58 were sells. The selected trades contributed $351.99 of ESwitch's $388.39 net. The strategy made $403.64 selling and lost $15.25 buying overall. ESwitch earned more than E03Q at all 20 combinations of two start dates, two cost assumptions and five nearby spreads. Drawdown was also higher at all 20.

[Reconciled differences](effects.csv) · [Directional and monthly results](components.csv) · [Strong signal checks](gaps/signals.csv)

## First simulation batch

In the [first 576 paths](SCENARIOS.md), ESwitch finished profitable at both costs 257 times, compared with 274 for E03Q. It earned more with lower drawdown at both costs on only 26 paths. Over 42 trading sessions the median ESwitch result was +$3.69 at standard costs and +$0.18 at higher costs. Its worst simulated drawdown was 10.11% compared with E03Q's 7.67%. ESwitch's standard-cost median was +$18.74 with alternating volatility, −$7.31 in a rally followed by decline and −$23.29 with randomized direction.

No new strategy beat its parent on the count of paths profitable at both costs. UCap's highest balance with all positions closed was $1,364.88 and its worst drawdown was 21.41%. The separate 2% adverse jump test cost up to 8.15% for ESwitch and 9.77% for USwitch. These jump losses are instantaneous stress calculations.

## A separate follow-up on trading costs

[The follow-up](guard/PLAN.md) was prompted by losses on the original December quote replay. EGuard keeps E03Q's entry checks, requires ATR to cover at least three estimated round trips, and avoids switching in unusually volatile conditions. EHalf uses the same checks and restores half the difference between E03Q's sizing factor and the full U04 factor. The original exposure ceiling stays at 4×.

On 2026 history EGuard earned $353.86 with 5.77% drawdown and EHalf earned $306.05 with 5.79% drawdown. Both were profitable at both costs on 45 of 84 overlapping historical restarts, below E03Q's 53 and ESwitch's 68. Both lost $5.70 in the older 2025 replay at higher costs.

We tested the two follow-ups on a further 576 newly constructed paths. Both controls were rerun on the same prices. Compare the strategies within this table using these controls.

| Second batch | Profitable at both costs | Both 21-session halves profitable at both costs | Median net, standard | Median net, higher | Worst drawdown |
|---|---:|---:|---:|---:|---:|
| E03Q | 274 / 576 | 131 / 576 | +$4.78 | +$4.23 | 8.21% |
| ESwitch | 271 / 576 | 138 / 576 | +$4.40 | +$2.09 | 11.25% |
| EGuard | 251 / 576 | 110 / 576 | +$2.28 | +$2.71 | 10.00% |
| EHalf | 249 / 576 | 110 / 576 | +$1.25 | +$2.68 | 9.99% |

Across the two batches, the unchanged E03Q earned money at both costs on 548 of 1,152 paths, versus 528 for ESwitch. ESwitch did slightly better on the stricter test of earning money in both halves at both costs, 246 versus 239 paths. Both batches use overlapping historical inputs. These counts cannot establish future probabilities. No account reached $4,000 with all positions closed.

[Second batch](guard/summary.csv) · [Second batch accounts](guard/results.csv) · [Historical accounts](guard/history.csv) · [Restarts](guard/window-summary.csv) · [Gap losses](guard/gaps.csv) · [Follow-up checks](guard/checks.csv)

## Recorded bid and ask quotes

Every account placed trades and lost money on the 15 archived sessions from December 4–24, 2026. Each of the 12 distinct policies faced the same 65 timing assumptions at two cost levels. These are 130 replays per policy on a single period. E03Q and ESwitch were also rerun as controls in the follow-up.

At standard fixed timing all four ESwitch overrides were shorts and hit their stops. At higher costs the variable-delay median loss was $26.43 for ESwitch versus $10.03 for E03Q. EGuard and EHalf matched E03Q in all 130 timing and cost combinations. At standard costs all four had a median loss of $21.24.

Candle simulations use a $0.22 spread, $0.10 adverse slippage per fill and $0.07 round-trip fees per ounce at standard costs. The higher test uses $0.32, $0.20 and $0.14 respectively. Quote replays preserve observed spreads. Eligibility and position sizes can change as costs change. [NFA guidance on hypothetical results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) describes the limits of simulated liquidity and slippage.

[Quote audit](quotes/QUOTES.md) · [Follow-up quote summary](guard/quotes/summary.csv) · [Original checks](checks.csv)

## Independent data and verification

The [offline checker](../../../scripts/research/m1_u04select_forward.py) verified the [frozen rules](forward-lock.json) for all 12 policies. It reproduced the 24 archived fixed-timing results in rehearsal. Zero independent demo sessions were available. The first eligible broker date is December 30, 2026. The checker reads previously saved and verified demo captures when run. It scores the first 21 and 42 completed sessions and verifies that later data does not change earlier fills. It does not collect prices or submit orders.

We checked 480 shortened histories and 96 original account comparisons in the first batch. Another 192 shortened histories and 96 account comparisons passed in the second. Every path included 42 days with 600 eligible one-minute decision times before the midday restriction. The tests used existing MT5 archives only.

## Reproduction

Use the project Python environment and the archived inputs. Run these scripts from `scripts/research` in the project root.

1. The [first implementation](../../../scripts/research/m1_u04select.py) is used by `m1_u04select_history.py`, `m1_u04select_markets.py`, `m1_u04select_quotes.py` and `m1_u04select_gaps.py`.
2. The [follow-up](../../../scripts/research/m1_u04select_guard.py) is used by `m1_u04select_guard_history.py`, `m1_u04select_confirm.py` and `m1_u04select_guard_quotes.py`.
3. `m1_u04select_audit.py` reconciles both batches, and `m1_u04select_view.py` builds the standalone interactive comparison.
4. Run `m1_u04select_forward.py` without arguments to check for eligible saved data. Use `--rehearse` to repeat the historical verification.
