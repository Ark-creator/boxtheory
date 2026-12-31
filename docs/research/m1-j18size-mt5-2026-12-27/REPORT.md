# Did adaptive exposure preserve U04’s profit?

**No tested rule delivered U04’s historical profit with the intended protection.** J18 with adaptive exposure up to 12× earned $1,027.80 on 231 sessions, up $405.86 from J18. That gain came with an estimated loss of up to 24.76% in the isolated 2% adverse jump test. On the recorded bid and ask prices the same model lost $45.56. Keep the existing strategies unchanged and the new versions offline.

[Interactive dashboard](index.html) · [Preselected rules](PLAN.md) · [Quote replay](quotes/QUOTES.md) · [Gap audit](gaps/GAPS.md) · [Follow-up](FOLLOWUP.md)

## Results on the same prices

This offline study used the saved MT5 XAUUSD-STDc archive, $1,000 initial capital and 1:500 modeled leverage. All dollar results are hypothetical, net of spread, slippage and fees. The full historical replay used 231 eligible sessions from February 2 through December 22, 2026. A separate account restarted with $1,000 on July 1 and ran for 125 sessions. Profit on the restart cannot be added to full-period profit.

| Strategy | Trades | Historical net | Max equity drawdown | July restart | Higher-cost full net | Worst 2% jump loss |
|---|---:|---:|---:|---:|---:|---:|
| U04 original | 241 | +$3,564.24 | 13.41% | +$1,507.67 | +$2,171.52 | 108.50% |
| JU, original sizing with J18 exits | 250 | +$3,189.07 | 14.91% | +$1,578.78 | +$1,594.91 | 108.52% |
| J18, fixed 4× | 325 | +$621.94 | 7.03% | +$189.77 | +$400.49 | 8.10% |
| F48, fixed 4.8× | 324 | +$729.64 | 8.38% | +$187.41 | +$375.80 | 9.79% |
| A48, adaptive to 4.8× | 356 | +$490.51 | 6.36% | +$106.94 | +$269.26 | 9.72% |
| F80, fixed 8× | 286 | +$1,394.14 | 11.08% | +$407.82 | +$777.02 | 16.21% |
| A80, adaptive to 8× | 349 | +$750.00 | 7.29% | +$79.78 | +$490.40 | 16.32% |
| F120, fixed 12× | 266 | +$2,424.68 | 11.57% | +$894.34 | +$916.46 | 24.43% |
| A120, adaptive to 12× | 353 | +$1,027.80 | 8.87% | +$141.23 | +$552.93 | 24.76% |

All three adaptive versions reduced historical drawdown relative to their fixed counterparts. All three also earned less at both cost levels. A120 retained 28.8% of U04’s standard-cost net. A48 was the only adaptive version within the planned 10% gap-loss threshold. Among accounts meeting that threshold, F48 earned the most on the full history, while J18 earned more in the July restart and higher-cost history and lost less on recorded quotes.

A gap test prices an independent shock to each open portfolio. Its worst result is separate from observed drawdown. A loss above 100% signals possible account exhaustion. Actual liquidation depends on the broker. The two 12× accounts had similar worst jump exposure because both could hold large positions when a shock occurred.

[Account results](history.csv) · [Historical trades](trades.csv) · [Stop adjustments](stops.csv) · [Gap details](gaps/summary.csv)

## How exposure changed

The 1:500 setting governs the margin calculation. A separate rule limits the total value of all open positions plus a new order relative to the smaller of balance and equity. Every model retains the 3.5% maximum planned risk per ticket and the 4% combined and daily budgets. Prices can jump past a stop or change while an order is in transit. A smaller limit at the next decision restricts new orders without forcing an existing position closed.

We ranked 12 sets of rules at three maximum exposures using 80 eligible days in 2025 and the first 106 eligible sessions of 2026. We included nine independent account starts on non-overlapping blocks in each setting. R03 led the ranking, with 20 of 27 block and ceiling combinations profitable at both costs. It beat R04 on the average of the six worst block results. We then held R03 fixed at all three maxima.

- **Reduce to 2×** when the sizing basis is at least 4% below the peak closed balance, volatility is too low relative to costs, volatility has doubled versus the preceding hour, or none of the four directional signals agrees with the trade.
- **Allow the higher limit** when at least two signals agree, recent average true range is at least three times estimated trading cost and volatility is within the specified bounds.
- **Stay at 4×** otherwise. The signals come from completed M5 and M15 candles for buys or M5 and M30 for sells, plus price progress over 10 and 30 minutes. The entry setups, targets, expiry and J18 trailing rules stayed fixed.

A120 applied the 2× ceiling on 221 fills, 4× on 51 and 12× on 81. Seventy-eight orders actually took total exposure above 4×. The 81 trades assigned the highest limit contributed $717.13 in total. Dropping their three best days reduces that contribution to $288.18 with the rest of the ledger held fixed.

The 307 trades shared by J18 and A120 opened and closed at identical prices. Different quantities contributed $381.51 of A120’s $405.86 advantage. The rest reflects changes in which later trades fit the budgets. When both accounts restarted in July, shared trades instead earned $33.89 less for A120. Its full advantage depended heavily on the early period used in development.

[Selection](selection.csv) · [Development accounts](development.csv) · [Matched trades](matched.csv) · [Profit contributions](contributions.csv)

## How did 42-session accounts perform?

Each rolling account lasted 42 sessions. We moved the start forward one session at a time from July onward. The 84 windows overlap by 41 sessions with their neighbors. Only two windows fit without overlap.

| Strategy | Profitable at standard costs | Median net | Profitable at higher costs | Higher-cost median |
|---|---:|---:|---:|---:|
| J18 | 71/84 | +$23.36 | 37/84 | −$9.01 |
| F48 | 73/84 | +$29.43 | 41/84 | −$3.15 |
| A48 | 42/84 | +$0.15 | 42/84 | −$8.11 |
| F80 | 84/84 | +$103.08 | 79/84 | +$65.47 |
| A80 | 50/84 | +$4.75 | 38/84 | −$18.79 |
| F120 | 84/84 | +$235.67 | 84/84 | +$128.47 |
| A120 | 58/84 | +$35.57 | 39/84 | −$14.53 |

At both costs A80 and A120 earned less than their respective fixed counterparts in every rolling window. F120’s historical consistency did not carry over to other prices. On the recorded quote sequence at main timing it lost $21.77 at standard costs and $55.56 at higher costs. It also experienced a 36.83% drawdown on one synthetic path at standard costs.

[Calendar restarts](windows.csv) · [Window summaries](window-summary.csv) · [Fixed versus adaptive](paired.csv)

## Recorded quotes and hypothetical price paths

The latest verified local capture contains 6,416,280 updates from December 4–24, 2026. These 15 sessions overlap the candle history. The main replay used a 150 ms quote check and 250 ms transit. Each of the 64 variable schedules replayed the same quotes with different delays.

| Strategy | Main quote net | Median variable net | Positive variable runs | Main net at higher costs |
|---|---:|---:|---:|---:|
| U04 | +$50.91 | −$23.07 | 25/64 | −$127.84 |
| J18 | −$9.62 | −$9.92 | 0/64 | −$14.62 |
| A48 | −$22.23 | −$24.04 | 0/64 | −$22.27 |
| A80 | −$40.47 | −$44.14 | 0/64 | −$22.27 |
| A120 | −$45.56 | −$52.10 | 0/64 | −$22.27 |

All three adaptive versions lost in every timing test at both cost levels. The five A120 trades assigned the 12× ceiling at standard costs lost $50.58 combined. Four hit stops. At higher costs no adaptive entry qualified for more than 4×. Execution timing alone was enough to turn U04's main gain into a negative median.

We generated 384 hypothetical 42-session paths using five-session blocks of 2026 changes, plus 192 paths from pairs of 21-session blocks taken from July onward. Both designs used twelve market conditions. Each path was shared across all accounts at both costs. The transformations and source draws are dependent. They stress the strategy and cannot estimate the probability of a future gain.

| Strategy | Positive / 384 | Median net | Worst drawdown | Positive / 192 | Median net |
|---|---:|---:|---:|---:|---:|
| U04 | 171 | −$24.32 | 41.95% | 82 | −$36.39 |
| J18 | 169 | −$9.24 | 17.03% | 85 | −$6.58 |
| A48 | 158 | −$17.67 | 12.05% | 60 | −$17.71 |
| A80 | 150 | −$20.07 | 12.79% | 64 | −$22.60 |
| A120 | 146 | −$23.51 | 13.34% | 60 | −$25.63 |

At standard costs A120 beat F120 on both net and drawdown on 220 of 384 short-block paths, including cases where both lost money. On 21-session blocks the count fell to 95 of 192. Each adaptive strategy achieved positive median net at both costs in just one of twelve conditions in the short-block study and none in the longer-block study.

**Across 10,368 primary synthetic account runs, only one reached $2,000 with positions closed and none reached $4,000.** The single doubling occurred for A80 under alternating volatility. These results do not support quadrupling the starting capital in one or two months.

[Recorded quotes](quotes/QUOTES.md) · [Scenario summaries](summary.csv) · [Market coverage](coverage.csv) · [Price draws](prices.csv) · [All synthetic results](results.csv)

## Did requiring gains before increasing size help?

We ran two additional checks after seeing the primary comparison. D12 removed A120’s 4% drawdown reduction, retaining all other limits. E12 also required the account to earn a profit before using exposure above 4×. It links additional gross value to half the gain above $1,000 under a hypothetical 2% jump on that added exposure. The maximum stays at 12×. Neither version entered the original selection.

| Model | Full net | Max drawdown | Worst 2% jump | Main quote net | High-cost July restart |
|---|---:|---:|---:|---:|---:|
| A120 | +$1,027.80 | 8.87% | 24.76% | −$45.56 | +$14.37 |
| D12 | +$1,180.86 | 10.82% | 24.76% | −$54.65 | −$15.03 |
| E12 | +$905.79 | 10.82% | 24.74% | −$19.66 | +$24.01 |

Waiting for gains reduced the short quote loss. Once equity grew, E12 could still reach 12×. It lost in all 64 standard-cost variable schedules. Its median on 192 long-block paths was −$15.63 at standard costs. Removing the drawdown reduction increased full-period profit but worsened drawdown and recorded losses.

[Follow-up rules](FOLLOWUP.md) · [Summary](followup-summary.csv) · [Price simulations](followup-results.csv) · [Historical and quote tests](followup-history.csv) · [Gap results](followup-gaps.csv)

## Decision and verification

A48 met 4 of 10 planned criteria. A80 and A120 each met 3. All three qualified in development, kept standard historical drawdown below U04 and earned a profit on both July restarts. A48 alone also met the gap criterion. **Keep J18 as a benchmark and preserve the earlier frozen demo comparison.** The proposed sizing rules should stay offline. A comparison of unmodified strategies on later demo data is still pending. No terminal connection or account action was taken.

The replay uses one ounce per lot and 0.01 lot increments. Costs per ounce are a $0.22 spread, $0.10 slippage per fill and $0.07 round-trip fee in standard candle runs. Higher-cost candle runs use $0.32, $0.20 and $0.14. Quote replays use observed bid and ask. The historical engine is a custom Python simulator. Candle highs and lows cannot establish the exact sequence of prices within a minute. See [MetaTrader’s execution testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) and [relative equity drawdown definition](https://www.metatrader5.com/en/terminal/help/algotrading/testing_report).

All 436 M1 research tests passed. The study reconciled cash from individual fills, stop movements, risk budgets and exposure limits. It checked the effect of removing later prices on earlier decisions and matched 261 previous quote outcomes. For reproduction use the project's private archives and the prefix `scripts/research/m1_j18size_` with `fit.py`, `history.py`, `markets.py`, `quotes.py`, `gaps.py`, `followup.py`, `verify.py` and `view.py`, in that order. The downloadable tables and dashboard exclude raw quote files and trading executables.

[Ten criteria](checks.csv) · [Full study design](PLAN.md)
