# Gold M1 | Can the account earn more in fewer sessions?

**P11 improved short-period results on candles. P12 earned the highest full-period candle profit with less drawdown than S06. Neither passed the recorded-quote checks.** Keep the existing forward comparison unchanged. There is insufficient evidence to use these results for real-money trading.

[Interactive comparison](index.html) · [Study plan](PLAN.md) · [All 13 cases and failed checks](summary.csv)

We used archived MT5 XAUUSD-STDc prices, $1,000 starting capital and modeled 1:500 leverage. Candle results cover 231 sessions from February 2 to December 22, 2026. The 15 sessions of recorded quotes cover December 4–24. The periods overlap. All net amounts include simulated costs. None are live earnings. The history was used in earlier research.

## The two useful changes

S06 normally risks 1% per entry and 2% with strong confirmation. After one losing exit, planned risk falls to 0.75%. After two or more it falls to 0.50% until a win. The account pauses when flat after a realized daily gain of at least 1%. Planned open and daily loss budgets remain 3% each. Actual losses may exceed a stop budget.

- **P11** clears the loss count each broker day while retaining the actual account balance. This permits a 1% or 2% first entry after a losing day. It can amplify the next loss as well as the next win.
- **P12** carries at most one loss into the next day. After multiple losses its next opening risk is 0.75%. It was identified after inspecting the complete study.

The [February–June screen](selection.csv) selected P11. It finished five sessions with at least $1,025 on 28 of 102 starts, compared with 24 for S06. Its continuous net in that period was lower, $204.30 versus $425.97. The $25 cutoff is a measurement of speed chosen for this test.

## Fresh $1,000 starts from July 1 through December 22

| Sessions | S06 profitable | P11 profitable | P12 profitable | S06 median net | P11 median net | P12 median net |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 79/121 | 82/121 | 81/121 | $18.67 | $23.24 | $19.80 |
| 10 | 88/116 | 97/116 | 95/116 | $39.56 | $43.41 | $41.86 |
| 20 | 87/106 | 90/106 | 92/106 | $81.19 | $99.39 | $90.76 |

P11 closed day five at or above $1,025 on 59 starts, S06 on 51 and P12 on 52. P11 had reached that level by a session close on 71 starts, so 12 gave back enough to finish below it. Its worst five-session loss was $71.38 versus $71.53 for S06. P11 outperformed S06 on 32 matched five-session starts, tied on 63 and underperformed on 26. The median difference on matched dates was zero.

The five-session advantage shrank across the full sample. P11 won 139/227 rolling starts, compared with 138 for S06 and 136 for P12. With doubled fees and slippage the counts fell to 127, 126 and 126. In consecutive five-session groups on the **continuous account**, S06 and P11 both won 29/46, while P12 won 27. P11 increased median five-session return from 0.84% to 1.54%, while the worst loss widened from 4.11% to 4.89%.

[Rolling results](horizons.csv) · [Continuous blocks](blocks.csv) · [Higher-cost starts](stress-starts.csv)

## Full continuous account

| Setup | Trades | Profitable weeks | Net | Max equity drawdown | Doubled fees and slippage | July restart |
|---|---:|---:|---:|---:|---:|---:|
| S06 | 264 | 27/47 | +$1,038.45 | 13.55% | +$663.27 | +$428.78 |
| P11 | 235 | 29/47 | +$965.15 | 13.40% | +$508.41 | +$631.23 |
| P12 | 260 | 29/47 | +$1,086.46 | 11.36% | +$648.22 | +$542.42 |

P12's $48.01 improvement over S06 disappeared with doubled fees and slippage. Its stressed drawdown was 14.68%, versus 17.79% for S06. In a separate earlier 80-session check, P12 earned $159.43 versus S06's $158.50 and P11's $165.68.

All six replacement entry strategies lost money over the full candle history. They tested a tick-volume-weighted reference, Bollinger band reentry, inside bars, compression retests, prior-hour sweeps and EMA20 reclaims. P01's body threshold was increased from 0.45 to 0.60 ATR using signal counts before profit testing. Shortening the time exit, limiting the target, adding ATR trailing and pausing after the first loss also earned less than S06. See [candle scenarios](candles.csv) and [trades](trades.csv).

## Can $1,000 double in one or two months?

No account touched $2,000 in realized balance in any of the 1,197 calendar replays. The two-month results illustrate the difference between frequent profits and larger profits.

| Setup | Profitable two-month starts | Worst finish | Median finish | Best finish |
|---|---:|---:|---:|---:|
| S06 | 179/189 | $962.66 | $1,114.72 | $1,343.06 |
| P11 | 186/189 | $976.45 | $1,106.89 | $1,365.11 |
| P12 | 173/189 | $958.90 | $1,126.92 | $1,329.98 |

These starts share many trades. Taking the first available start after each two-month test ends leaves five complete examples. S06 and P11 both won five, while P12 won four. Results are too dependent on the dates to estimate future odds. [Calendar summary](month-summary.csv) · [Nonoverlapping starts](month-disjoint.csv)

## Why the short-term gain remains uncertain

The quote replay used 6,416,280 recorded ticks. The main scenario models a 150 ms price check and 250 ms transmission. Recheck adds 150 ms on refreshed requests. Delay values are assumptions. The [MT5 tester guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains execution delay simulation and separate forward periods.

| Setup | Main net | Main trades | Extra check | Doubled fees and slippage | Last 7 sessions restarted |
|---|---:|---:|---:|---:|---:|
| S06 | −$46.82 | 17 | −$48.87 | −$53.49 | −$39.06 |
| P11 | +$9.80 | 13 | −$72.34 | −$22.21 | −$23.59 |
| P12 | −$37.81 | 17 | −$48.61 | −$45.37 | −$36.25 |

After removing December 14 entries and recalculating position sizes, P11 lost $42.51 and S06 lost $42.76. P11's original $56.63 advantage fell to $0.25. The best quote net among all 13 setups came from P05 at $17.74 on just nine trades. P05 lost $196.90 in the full candle test. No strategy passed all checks.

[Quote tests](ticks.csv) · [Session omissions](omit-quote-day.csv) · [Quote restarts](quote-starts.csv)

Reproduce the study with `scripts/research/m1_pace.py` in the existing Python environment with private archives. Base candle assumptions are $0.22 spread per ounce, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Wider spread uses $0.32. The new cases remain exploratory until tested on later quotes. This work did not connect to a terminal or change an Expert Advisor.
