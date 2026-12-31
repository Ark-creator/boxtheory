# Gold M1 | Do daily or weekly pauses help?

**The daily pause improved short-period results on historical candles. All 13 strategies lost money in the delayed quote replay. Keep S06 and S07 in offline research.** No strategy passed the checks in the [test plan](PLAN.md).

[Open the interactive comparison](index.html) · [Review all 13 results](summary.csv) · [Inspect the early selection](selection.csv)

The simulations used a fresh $1,000 balance, 1:500 modeled leverage and archived XAUUSD-STDc prices from MT5. All dollar results include modeled trading costs. The 231-session candle sample runs from February 2 through December 22, 2026. The separate 15-session quote sample covers December 4–24. The dates overlap. Results cannot be added together.

## Which strategy improved?

**S07 was selected before scoring July onward.** In the February–June comparison, S07 finished ahead on 56 of 102 five-session starts. S06 had 55. The two tests used L21 R02's BUY retest signals and retained SELL signals. Both apply the same risk controls as S03. The only difference from S03 is when to stop taking new trades.

- **S07** pauses for the rest of the broker week after all positions close and the realized weekly gain reaches at least 1.5%. The budget resets on Monday.
- **S06** pauses for the rest of the broker day once all positions close and the realized daily gain reaches at least 1%. It triggered on 65 days in the full candle test. A 1% gain is a trigger, never a promised return.
- **S03** uses 1% planned risk on ordinary signals and 2% on strongly confirmed signals. After one losing exit it uses 0.75%, then 0.50% after two or more consecutive losses until a win. It limits planned combined exposure and the daily loss budget to 3% each. Original exits stay in place.

S06 became the more interesting candidate after inspecting all results. Its advantage needs fresh validation. All of the history, including July–December, has been used in previous work.

| Continuous account | Net profit | Max equity drawdown | Profitable weeks / 47 | Net with doubled fees and slippage | Stressed drawdown |
|---|---:|---:|---:|---:|---:|
| L21 R02, 2% fixed | +$1,705.94 | 39.61% | 21 | +$736.49 | 49.94% |
| L21 R10, shown as L10 | +$564.40 | 20.70% | 19 | +$397.13 | 21.86% |
| WF1 R10, shown as W10 | +$691.30 | 17.67% | 20 | +$424.02 | 20.72% |
| S03, original exits | +$524.50 | 19.16% | 19 | +$280.01 | 24.15% |
| **S06, daily pause** | **+$1,038.45** | **13.55%** | **27** | **+$663.27** | **17.79%** |
| S07, weekly pause | +$393.40 | 16.10% | 26 | +$227.52 | 16.74% |

S06 kept 60.9% of R02's total net profit. Its 264 trades included 82 buys and 182 sells. It held up to four trades at once and never held opposing sides together. The median week earned $12.52 and the worst lost $98.17. S06 made $855.16 at the wider spread and $715.95 with entries on March 18–19 omitted. R02 made $483.44 with those entries omitted. In a separate July restart S06 made $428.78, S07 made $151.20 and R02 made $205.78.

The 3% controls apply when opening orders. Actual losses can exceed a stop budget. On February 17, one S06 trade lost 0.57% against a 0.50% budget. The full drawdown includes open positions and accumulated losses across sessions.

## What happened over shorter periods?

Each start resets the account, open positions and loss streak. Indicators still have historical warmup data. Flat outcomes remain in the denominator. A fresh five-session period may span two broker weeks. The table counts profitable endings, including every eligible start in each period.

| Sessions | R02 all starts | S07 all starts | S06 all starts | S06 median balance | S06 worst balance | S06 profitable from July |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 118/227 | 135/227 | 138/227 (60.8%) | $1,008.11 | $928.47 | 79/121 |
| 10 | 137/222 | 137/222 | 162/222 (73.0%) | $1,025.19 | $894.17 | 88/116 |
| 20 | 136/212 | 141/212 | 179/212 (84.4%) | $1,057.47 | $877.53 | 87/106 |

In the later split S07 finished ahead of $1,000 in 75/121, 78/116 and 71/106 periods respectively. R02 recorded 60/121, 65/116 and 54/106. S06 beat R02 on 80 of the 121 matched five-session starts. Across the full sample S07 had a higher five-session median balance of $1,013.51 than S06.

Choosing only consecutive nonoverlapping groups from the first session leaves 46 five-session periods. S06 and S07 each won 28, compared with 24 for R02. For 20 sessions S06 won 9 of just 11 groups. Under doubled slippage and fees, S06's overlapping five-session share fell to 55.5% and its 20-session share to 76.9%. Overlapping periods share many trades. These percentages do not measure the probability of future profit.

[All rolling results](horizons.csv) · [Early, later and nonoverlapping groups](split-summary.csv) · [Higher costs](stress-summary.csv) · [Weekly accounts](weekly.csv)

## Could $1,000 reach $2,000 in one or two months?

No calendar window among the four strategies finished at $2,000. Only R02 reached $2,000 while flat during any window. All eight such two-month starts included March 18–19. R02's best final two-month balance was $1,981.22. The continuous February account first reached $2,000 in realized balance on March 19 for R02 and November 27 for S06.

| S06 calendar period | Profitable | Losing | Worst finish | Median finish | Best finish |
|---|---:|---:|---:|---:|---:|
| One month | 180/210 | 30 | $896.11 | $1,066.14 | $1,257.21 |
| Two months | 179/189 | 10 | $962.66 | $1,114.72 | $1,343.06 |

These fresh calendar starts use variable numbers of trading sessions. The highest S06 equity drawdown in any two-month start was 13.55%. The worst ending balance alone misses temporary losses. [Calendar summary](month-summary.csv) · [All 1,596 starts](month-windows.csv)

## Why keep real-money trading off?

The same December dates were already difficult on candles. The replay then applied recorded bid and ask prices from 6,416,280 MT5 quotes. The combined timing assumes a 150 ms price check followed by 250 ms transmission. The additional check adds 150 ms on a refreshed request. These are scenarios, with no broker latency measurement.

| December 4–24 | Same-date candles | Immediate quotes | Combined timing | Combined fills | Additional check |
|---|---:|---:|---:|---:|---:|
| L21 R02 | −$113.07 | −$118.96 | −$96.65 | 7 | −$96.65 |
| WF1 R10 | −$14.26 | −$15.51 | −$5.71 | 11 | −$34.90 |
| S06 | −$12.72 | −$14.34 | −$46.82 | 17 | −$48.87 |
| S07 | −$76.62 | −$78.63 | −$51.63 | 18 | −$48.87 |

With combined timing, both S06 and S07 won only 5 of 11 five-session starts. Each lost money separately on December 4–15 and December 16–24, and neither reached 20 fills overall. The small sample and sensitivity to timing leave profitability unresolved. [Detailed quote tests](ticks.csv) · [Quote restarts](quote-summary.csv) · [Quote coverage](coverage.csv)

## Reproduction and next test

This was an offline Python replay using MT5 archives. No terminal connection, order submission or EA changes were made. Base candles use $0.22 spread per ounce, $0.10 adverse movement per fill and $0.07 round-trip commission per ounce. The wider spread is $0.32. The higher-cost test doubles slippage and commission. The three controls reproduced their archived results. All 117 independent endpoint checks agreed with the rolling account balances. [Endpoint audit](window-audit.csv) · [Candle trades](trades.csv) · [Quote trades](tick-trades.csv)

With the existing private archives, run `scripts/research/m1_short.py` and then `scripts/research/m1_short_months.py` in the project Python environment. For a new comparison, freeze R02, S06 and S07 before collecting new demo quotes. The first script accepts `--demo <verified-capture-folder>` for a separate offline replay and rejects dates through December 24. Historical replay parity was checked for all 15 timing and strategy combinations. No eligible later demo capture was available for an independent test. The [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) explains forward testing and simulated execution delays.
