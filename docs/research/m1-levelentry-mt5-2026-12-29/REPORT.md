# Gold M1 entry tests

**Keep E03Q with a midday break as a demo research candidate.** It improved the historical replay and two batches of simulated gold prices. It lost money in all 130 runs using recorded bid and ask quotes. None of the six original entry filters passed all nine checks. There is no evidence here for risking real money or expecting $1,000 to grow to $4,000 in one to two months.

[Interactive comparison](index.html) · [Original test plan](PLAN.md) · [Checks](checks.csv) · [Recorded quotes](quotes/QUOTES.md) · [Sudden price jumps](gaps/GAPS.md)

## The most useful finding came from trading hours

The original strategy could open trades from 09:00 to 18:59 broker time. In a separate July 1 restart, E03Q trades entered between 12:00 and 14:59 lost $35.51. After observing this we [tested skipping each of three blocks](hours/PLAN.md). Skipping midday means accepting entries from 09:00 through 11:59 and from 15:00 through 18:59. Open positions still use normal stops, targets and exits. The archive does not establish a date-specific conversion to New York or London hours.

The clock rule is exploratory because the loss that suggested it came from the same history. We replayed each account from scratch. Skipping trades can change later eligibility, position sizes and exits. All tests used archived MT5 XAUUSD-STDc, $1,000 equivalent, 1:500 leverage and unchanged parent risk rules. Each new account had a maximum planned loss of 3.5% per order, 4% combined and 4% per day. Execution can exceed those budgets.

| Entry hours | Net over 231 sessions | Max equity drawdown | Net at higher costs | July restart net | Median on recorded quotes |
|---|---:|---:|---:|---:|---:|
| E03Q original | +$206.42 | 5.72% | +$203.10 | +$5.49 | −$18.11 |
| E03Q skip midday | **+$289.88** | **3.75%** | +$228.51 | +$55.71 | −$21.24 |
| UE48 original | +$304.20 | 5.20% | +$269.19 | −$10.38 | −$24.91 |
| UE48 skip midday | +$367.15 | 5.10% | +$250.79 | +$44.79 | −$24.66 |

The full historical period runs from February 2 to December 22, 2026. All columns use standard costs except the higher-cost column. The July restart spans 125 sessions. The last column uses 64 variable delay schedules on the same 15 recorded sessions. Price, spread and execution timing affect entry selection, so the two cost settings can generate different trades.

- **Activity.** E03Q skipping midday took 296 trades, 96 buys and 200 sells. That is 1.28 per session across 231 sessions. It traded on 125 days. The maximum gross exposure at entry stayed at 4×. A separate hypothetical 2% adverse move cost up to 8.08% of equity, versus 9.70% for UE48 skipping midday.
- **Restarts.** E03Q skipping midday was profitable at both costs in 53 of 84 overlapping historical 42-session restarts, versus 36 for E03Q. Only two intervals fit consecutively without overlap. UE48 rose from 35 to 36. The separate 80-session 2025 replay earned $12.18 for E03Q skipping midday and lost $11.06 for UE48 skipping midday.
- **Sensitivity.** E03Q skipping midday earned more than E03Q at nine of ten spread and cost settings in the full replay. In the July restart it earned more with smaller drawdown at all ten settings.
- **Execution.** In the standard fixed-delay quote replay, skipping midday avoided $3.74 of E03Q losses but reduced the remaining trades' result by $6.77. The account ended down $19.30. The median with higher costs and variable delays was −$10.03. All six hour exclusions across both parents lost money on every quote replay. No unused independent demo session was available.

[Hour-by-hour totals](sessions.csv) · [Replayed exclusions](hours/history.csv) · [Restarts](hours/midday-summary.csv) · [Spread checks](hours/midday-spread.csv) · [Quote timing](hours/quote-summary.csv) · [Gap losses](hours/gaps.csv)

## A second simulation checked the fixed time rule

Each path covers 42 sessions. We count a path only if the account finished above $1,000 under both standard and higher costs. A second batch used 48 additional price sequences after we [fixed the midday rule](hours/CONFIRM.md). Each sequence generated 12 market conditions. These 1,152 related paths reuse historical prices. They cannot establish the probability of a future profit.

| Strategy | First batch / 576 | Second batch / 576 | Total / 1,152 | Median net, standard | Median net, higher | Worst drawdown |
|---|---:|---:|---:|---:|---:|---:|
| E03Q | 264 | 254 | 518 | +$2.84 | +$4.76 | 9.24% |
| E03Q skip midday | 314 | 303 | **617** | +$7.49 | +$6.47 | 8.92% |
| UE48 | 244 | 215 | 459 | −$0.06 | +$4.09 | 7.48% |
| UE48 skip midday | 291 | 277 | 568 | +$8.64 | +$6.22 | 8.10% |

The modified E03Q had a profit in **both 21-session halves at both costs** on 246 paths. Its standard-cost median was +$22.33 with alternating volatility, −$4.09 in quiet ranges and −$14.37 under random direction changes. In the second batch alone its worst drawdown rose from 7.53% to 7.82%. The highest balance with no positions open for E03Q skipping midday across both batches was $1,193.12. No account reached $4,000.

[First batch with all three exclusions](hours/summary.csv) · [Second batch](hours/confirm-summary.csv) · [Combined results by market condition](hours/pooled.csv)

## How the six entry filters performed

These comparisons used only the first batch of 576 paths. The five most recent completed M1 candles were compared with the preceding 30-minute range. A wick through a level is a proxy for a sweep. The candle archive does not identify liquidity or the orders behind the move. The session filter compared price to the hour preceding each of the three broker-time blocks. Each variant retained its parent's sizing, stop-loss, take-profit and trailing rules.

| Model and rule | Trades | Historical net | Max drawdown | Positive at both costs / 576 | Checks / 9 |
|---|---:|---:|---:|---:|---:|
| LE01 sweep | 37 | +$2.46 | 0.97% | 202 | 3 |
| LE02 false breakout | 112 | +$3.02 | 2.30% | 276 | 5 |
| LE03 support or resistance rejection | 43 | +$8.22 | 0.95% | 244 | 3 |
| LE04 session range | 181 | +$154.89 | 6.48% | 251 | 3 |
| LE05 combined on E03Q | 246 | +$156.54 | 6.00% | 253 | 2 |
| LE06 combined on UE48 | 245 | +$198.20 | 6.07% | 239 | 3 |

LE02 produced a median of +$0.75 over 42 simulated sessions at standard costs. It lost $7.76 over the full historical period at higher costs and placed no trades on the recorded quote sample. LE05 avoided $142.76 in losses on missing E03Q trades but also missed $188.75 in profit. New and resized trades reduced the final result by a further $3.88. Across the 780 recorded-quote runs for the six filters, 455 lost money and 325 had no fills.

[Historical results](history.csv) · [Trade changes](effects.csv) · [Ledger](trades.csv) · [Stops](stops.csv) · [First-batch price scenarios](SCENARIOS.md)

## Verification and limitations

The quote sample covers December 4–24, 2026, with 6,416,280 recorded bid and ask updates. We matched 390 prior quote control runs and 144 simulated control replays. In 432 truncated first-batch runs, removing the final 21 sessions preserved first-half trades and balances. Additional checks verified the second batch and all historical entries. Historical and synthetic prices use a $0.22 spread, $0.10 per fill slippage and $0.07 round-trip fee per ounce. Higher costs use $0.32, $0.20 and $0.14 respectively. Recorded quote replays retain the observed spread. The [NFA guidance on hypothetical results](https://www.nfa.futures.org/rulebooksql/rules.aspx?RuleID=9025&Section=9) explains why modeled liquidity and slippage can differ from actual trading.

All work was offline. No live or demo orders were submitted. The [existing demo comparison](../m1-ueadaptive-mt5-2026-12-29/forward-lock.json) remains unchanged and covers the prior models. The midday exclusion still needs independent data.

## Reproduce the comparison

Use the project Python environment and archived inputs. The [strategy](../../../scripts/research/m1_levelentry.py) defines the six entry filters. Run the following scripts under `scripts/research` in order.

1. `m1_levelentry_history.py`, `m1_levelentry_markets.py`, `m1_levelentry_quotes.py` and `m1_levelentry_gaps.py` reproduce the original study.
2. `m1_levelentry_hours.py`, `m1_levelentry_hours_quotes.py` and `m1_levelentry_sensitivity.py` reproduce the time-of-day checks.
3. `m1_levelentry_confirm.py` and `m1_levelentry_pool.py` generate the second batch and combine the paired outcomes.
4. `m1_levelentry_audit.py` verifies the results and `m1_levelentry_view.py` rebuilds the standalone comparison.
