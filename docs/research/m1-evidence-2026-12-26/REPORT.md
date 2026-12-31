# Ten new M1 gold trials · December 26, 2026

**The new strategy failed validation.** Round 9 earned $53.13 on the 61 days used to design it. It lost $72.61 on the 154 earlier sessions and $5.92 on the four newest complete sessions. Its full 231-day account ended at **$965.02** from a simulated $1,000. More frequent entries made the result worse.

[Interactive balance chart](comparison.html) · [Daily balances](daily.csv) · [All comparisons](comparison.csv) · [Study plan](PLAN.md) · [Frozen choice](selection.json) · [Replay results](validation.json)

## What changed with the longer history

All accounts use 1:500 estimated leverage and 0.10% planned risk per ticket. These are continuous broker M1 simulations from February 2 through December 22, 2026. They include the development period. Active and inactive trading days count toward the daily average. Drawdown includes open trades.

| Strategy | Closed | Trades/day | Net | Worst drawdown | Doubled slippage and fees | Wider spread |
|---|---:|---:|---:|---:|---:|---:|
| Prior Round 19 | 314 | 1.36 | +$12.96 | 3.21% | −$6.12 | −$7.20 |
| Prior Local 15, fixed | 874 | 3.78 | −$37.22 | 7.40% | −$82.83 | −$57.55 |
| Prior Local 15, trailing | 932 | 4.03 | −$32.96 | 6.46% | −$88.01 | −$57.81 |
| **New Round 9** | **624** | **2.70** | **−$34.98** | **7.92%** | **−$68.95** | **−$71.33** |

Round 9 traded on 203 days, with 326 buys and 298 sells. Of its 624 tickets, 229 ended positive. There were 188 target exits, 375 stops and 61 time exits. Its profit factor in dollars was 0.90. Volume ranged from 0.03 to 0.45 lots, with a median of 0.21. Peak estimated margin was $5.97. No entry was rejected for insufficient margin.

**The key failure was the extra trading.** The 374 entries triggered only by the additions lost $57.51. The 250 trades matching the earlier strategy's signals earned $22.53. The combination can displace original trades through open positions, spacing and daily limits, so this attribution differs from running Round 19 on its own. The prior strategy made money at base costs but lost money in both cost sensitivity tests. None of these results supports live trading or increasing lot size.

## Why these techniques were tried

- [John Bollinger's rules](https://www.bollingerbands.com/bollinger-band-rules) describe an outside close as a possible continuation and caution against trading on a touch alone. [StockCharts' BandWidth guide](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/bollinger-bandwidth) describes contraction before a breakout. Rounds 1–3 tested continuation, contraction and a confirmed return inside the band.
- [Borgards, Czudaj and Hoang](https://pmc.ncbi.nlm.nih.gov/articles/PMC9759686/) investigated reversals after large moves across commodity futures including gold during 2019–2020. Round 4 required a completed reversal candle. The five-minute lookback, 2.5 ATR threshold and 25% retracement are original study choices.
- [Batten and colleagues on moving averages](https://ideas.repec.org/a/eee/intfin/v52y2018icp102-113.html) found some longer parameter choices more predictive than conventional settings. [Their research on precious metal trading through the day](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0174232) documents variation in volatility and spreads. These findings motivated the moving-average and time filters. The studies do not establish an edge for these exact rules, this broker or the 14:00 cutoff.
- [Jin's study of Shanghai gold futures](https://www.sciencedirect.com/science/article/abs/pii/S1042443121001876) found that apparent technical-trading opportunities were difficult to sustain after accounting for costs and repeated testing. This study reports the rejected rounds and separates the development results from the evaluation windows.

## Ten sequential rounds

The 61 development sessions run from September 7 through November 30. Existing Round 19 signals always take priority. Changes apply to additional entries only. All ten use a fixed target capped at twice the initial quote-to-stop distance and the same risk rules.

| Round | Rule and lesson | Trades/day | Base net | Stressed net | Wide net | Largest drawdown across costs |
|---|---|---:|---:|---:|---:|---:|
| 1 | Trade a 20-bar, two-standard-deviation outside close with trend and follow-through. Extra trades lost $10.04. | 2.10 | $27.43 | $17.64 | $19.62 | 0.87% |
| 2 | Require relative band width to contract at least 25% first. Losses on additions shrank, but frequency fell below two. | 1.82 | $35.57 | $26.65 | $25.95 | 0.73% |
| 3 | Try the other direction after a close back inside. It lost in every month. | 4.61 | −$35.41 | −$54.75 | −$28.15 | 6.09% |
| 4 | Require a five-minute shock and a 25% reversal. Base profit recovered but doubled costs erased it. | 4.56 | $5.80 | −$12.67 | $23.23 | 3.57% |
| 5 | Take the reversal only toward the SMA100/200 trend. Drawdown fell, but extra trades still lost $11.15. | 3.46 | $20.34 | $4.71 | $37.71 | 1.85% |
| 6 | Restrict those entries to afternoons with ATR14 at least $2. Extra trades earned $8.58. | 2.33 | $46.89 | $35.29 | $28.75 | 1.13% |
| 7 | Scale the ATR hurdle to 0.05% of price. A modest improvement remained concentrated in November. | 2.30 | $48.01 | $36.48 | $30.13 | 1.13% |
| 8 | Add failed 15-minute breaks aligned with SMA100/200 throughout the session. Frequency rose, but October weakened. | 3.23 | $46.21 | $31.09 | $31.76 | 1.32% |
| **9** | **Reserve these extra range failures for mornings, and the additional shocks for afternoons. Best worst-case development net.** | **2.59** | **$53.13** | **$39.69** | **$32.84** | **0.95%** |
| 10 | Require the afternoon reversal to clear the prior candle body's midpoint. The tighter confirmation cost profit. | 2.54 | $50.89 | $37.72 | $30.56 | 0.95% |

The selection rule favored the highest minimum net across three cost settings after activity, monthly profitability and drawdown screens. The score for Round 9 was $32.84. It was frozen before any profit calculation on the extended history. The other nine configurations were not ranked on the evaluation windows. None of the earlier-session or post-December 16 outcomes was used to modify the choice.

## Round 9 checks

Every row here begins separately with $1,000. Some dates overlap, so results cannot be added. The development window earned 52% of its gain in November alone.

| Period | Days | Tickets | Net | Equity drawdown | Stressed net |
|---|---:|---:|---:|---:|---:|
| Sep 7–Nov 30, development | 61 | 158 | +$53.13 | 0.65% | +$39.69 |
| Feb 2–Sep 4, earlier broker M1 | 154 | 431 | −$72.61 | 7.92% | −$92.76 |
| Dec 1–16, broker M1 | 12 | 23 | −$6.06 | 0.88% | −$7.22 |
| Dec 17, 18, 21 and 22, newer broker M1 | 4 | 12 | −$5.92 | 0.68% | −$6.24 |
| Dec 4–15, recorded bid and ask | 8 | 16 | −$2.86 | 0.68% | −$3.67 |
| Jul–Aug, separate Twelve Data feed | 44 | 56 | −$23.91 | 2.53% | −$25.32 |

Waiting one second to enter on recorded ticks worsened net to −$5.80. The four latest days are a short check. Other studies previously inspected the older December and Twelve Data windows. The earlier broker months are retrospective, not a live forward run. All main windows reached ten positions. Profit, drawdown, delayed entry and recent-session tests failed.

## Data and execution

The MT5 terminal was closed. The study read the locally cached XAUUSD-STDc price history without starting it. The offline reader accepts only the specific snapshot and checks its SHA-256 and bar structure. It confirmed 253 daily summaries, then matched every field of 100,152 overlapping M1 bars, 1,903 H1, 498 H4 and 83 D1 against earlier SDK exports. January supplied warmup. The 317,065 test M1 bars provided 138,600 decision minutes. April 3 was absent and December 23 ended at 06:38, so neither was traded. No later complete date was available in that file.

The broker M1 spread proxy is $0.22 per ounce, with $0.32 as a wider scenario. The separate feed assumes $0.37 on a UTC+3 calendar proxy. The recorded tick check uses actual bid and ask. Adverse fills are $0.10 per ounce each way with a $0.07 round-trip fee. Stress doubles both slippage and fees including sizing reserves. One lot represents one ounce for this symbol. The study sizes down to 0.01 steps and allows two same-direction tickets under the existing controls. A gap can exceed the planned loss. Fixed-spread bars cannot reproduce execution at individual quotes. Bar drawdown conservatively allows favorable then adverse extremes and takes a stop first in ambiguous bars.

These are Python simulations. The compiled MT5 expert is for Strategy Tester only. Its translated signal logic matched 495,000 decisions across three modes and two feeds. Native tester execution has not been verified. No real or demo trades were placed.

For offline reproduction with the private archives, run `python -B scripts/research/m1_evidence.py --check --fixtures` and then `node scripts/research/render_m1_evidence.cjs`. The ZIP excludes account files and market history.
