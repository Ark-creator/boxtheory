# Gold M1 | Why S06 missed profitable trades

**Keep S06 as the reference for research. Leave real-money trading off.** Seven of 55 combinations made money at the main simulated timing. None passed the full screen. The highest net profit on the recorded quotes depended on one winning day and a narrow timing assumption.

[Interactive comparison](index.html) · [Predefined tests](PLAN.md) · [All execution results](execution.csv) · [Candle results](summary.csv)

All tests used archived XAUUSD-STDc data from MT5 and a $1,000 starting balance with modeled 1:500 leverage. This was an offline Python study. No live terminal was accessed and no orders were sent. Candle history covers 231 sessions from February 2 to December 22, 2026. Quote history covers 15 sessions from December 4 to 24. The two samples overlap and were used in previous research.

## The price check changed which trades opened

S06 risks 1% on ordinary signals, 2% on strongly confirmed signals, 0.75% following one loss and 0.50% after two or more until a win. It pauses new entries when flat after earning at least 1% for the day. The two 3% limits apply to planned combined exposure and the daily budget. Actual losses can exceed a plan. A missed entry can change the entire sequence of later trades.

| S06 with the original quote policy | Completed trades | Net after costs |
|---|---:|---:|
| Immediate simulated fill | 16 | −$14.34 |
| 250 ms transmission only | 16 | −$13.01 |
| 150 ms price check only | 17 | −$48.00 |
| Price check and transmission | 17 | −$46.82 |
| Both plus another 150 ms check on refresh | 9 | −$48.87 |

With transmission alone, the same 16 trades opened and the account earned $1.33 more. With both delays, 14 trades matched the immediate run by entry minute and side. Changes in those 14 trades cost $18.89, two excluded trades cost $2.19 in net opportunity and three new trades lost $11.40. Together they account for the $32.48 deterioration. Valuing the lot changes on matched entries at the original profit per lot gives a $20.55 loss from sizing, partly offset by changes in per-lot outcomes.

On December 8 at 13:00 broker time, the ask fell $0.15 before dispatch. S06 caps refreshes at the smaller of $0.10 and 5% of the signal ATR. The cap was $0.0711 on that entry. Even doubling the tolerance left a $0.1421 cap. The skipped buy had earned $9.77 in the immediate replay. The delayed account instead took two later losses, carrying a smaller risk tier into the December 14 winner. That trade earned $13.38 instead of $54.70.

[Entry matches](matched-entries.csv) · [Profit differences](attribution.csv) · [Simulated requests](requests.csv)

## Market filters and short periods

The fixed February–June selection rule picked F04, which skips a signal after a candle at least 1.5 times its ATR. It won 62 of 102 five-session starts against S06's 55. From July onward it won 75 of 121 versus S06's 79. None of the ten filters improved on 79. Every period restarted flat at $1,000. These periods overlap. The counts cannot be treated as independent odds.

| Market rule | Full candle net | Max equity drawdown | Net at doubled fees and slippage | Stressed drawdown | Profitable 5-session starts from July |
|---|---:|---:|---:|---:|---:|
| S06 baseline | +$1,038.45 | 13.55% | +$663.27 | 17.79% | 79/121 |
| F04 skip large candles | +$777.40 | 11.16% | +$685.40 | 12.57% | 75/121 |
| F02 skip choppy moves | +$676.40 | 12.84% | +$421.15 | 18.12% | 62/121 |
| F05 require recent quote activity | +$155.20 | 19.94% | +$61.25 | 22.28% | 61/121 |

F04 reduced maximum drawdown and improved the worst five-session finish from $928.47 to $949.05. Its full-period net was $261.05 lower. It also earned less on the separate 80-session historical check from 2025, $46.10 versus $158.50. Keep it available as a comparison for reducing losses.

[Initial selection](selection.csv) · [All 5, 10 and 20-session results](horizons.csv) · [Full and earlier runs](candles.csv)

## Timing and spread sensitivity

We replayed 6,416,280 archived quotes with observed spreads. The main timing assumes 150 ms for the price check and 250 ms in transit. Only one refresh while flat is allowed. A second price change in the recheck scenario cancels the request. After dispatch, the quantity, stop and target stay fixed through simulated transmission.

| Market and execution policy | Main net | Fills | Extra check | Last 7 sessions restarted | Profitable timings / 16 |
|---|---:|---:|---:|---:|---:|
| S06 with E0 original | −$46.82 | 17 | −$48.87 | −$39.06 | 0 |
| F04 with E2 equal or better refresh | −$46.09 | 13 | −$44.10 | −$47.69 | 0 |
| S06 with E3 half tolerance | −$28.15 | 14 | −$39.54 | −$20.35 | 0 |
| F02 with E3 half tolerance | +$41.74 | 10 | −$32.69 | −$8.54 | 4 |
| F05 with E3 half tolerance | +$15.86 | 9 | −$28.02 | −$33.18 | 12 |

F04 with E2 was the primary alternative. F02 and F05 with E3 stand out only after reviewing the results. No combination reached the study minimum of 20 fills at the main timing. F02 with E3 was profitable only at the 150 ms check across four transmission delays. With 250 ms transmission and a 300 ms check it lost $28.59. In the main test its December 14 short earned $54.46. A $0.03 price change passed a $0.0322 limit. The additional check rejected the order.

[Timing grid and stresses](ticks.csv) · [Simulated trades](tick-trades.csv) · [Reasons for each decision](signals.csv)

## Additional checks after reviewing the results

We reran four cases while removing each session's entries in turn and retained the original indicator history. Omitting December 14 turned F02 with E3 from +$41.74 to **−$12.34** after recomputing all subsequent entries and sizes. This combination won six of eleven overlapping five-session quote starts. All six ten-session starts made money, and all six included December 14.

We also drew 100 different timing schedules from the same 16 pairs with equal weight, seed 20261226. Each signal minute received a pair before trading, shared across strategies. F02 with E3 ended positive on 67 schedules, with median +$6.30 and a range of −$56.31 to +$48.91. S06 with E0 was positive on 13 schedules, with median −$51.89. The primary F04 with E2 never finished ahead. These are sensitivity checks using the same dates, with no measured broker latency distribution.

[Separate day omissions](day-omissions.csv) · [Variable delays](variable-delays.csv) · [Short quote replays](quote-windows.csv)

## Reproduction and next evidence

Base candles assume $0.22 per ounce spread, $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. The wider spread uses $0.32. The stress cases double fees and slippage. All amounts are modeled. Each subperiod starts fresh and cannot be added to the others.

With the existing private archives, run `scripts/research/m1_dispatch.py` in the project Python environment. The saved ledgers cover eight scenarios per combination. All 6,890 request records and 3,537 simulated fills in those scenarios were checked against the tape. Counts repeat market events across scenarios. The remaining timing grid cells are summarized separately.

The next useful evidence is a new MT5 demo capture with recorded checking and transmission times where available. Freeze S06 with E0, F04 with E2, S06 with E3 and F02 with E3 for that comparison. The offline script accepts `--demo <verified-capture-folder>`, rejects overlapping dates through December 24 and saves results separately. Replay parity passed on the historical archive for all 16 frozen strategy and timing combinations. No later verified demo capture was available. The [MT5 testing guide](https://www.metatrader5.com/en/terminal/help/algotrading/testing) describes forward testing and execution delay simulation.
