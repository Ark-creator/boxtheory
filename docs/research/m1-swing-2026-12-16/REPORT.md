# GoldLogic M1 Swing failed its later tests

16 December 2026 · XAUUSD-STDc · Broker calendar dates

**Do not put real money behind this build.** The highest-ranked settings gained 5.36R in development, then lost 9.60R over the next 24 trading days. The last eight days lost another 10.84R on recorded bid/ask ticks. Both buy and sell trades lost in each later period. The second ticket did not rescue the strategy.

One R is the absolute distance from a ticket's simulated entry fill to its initial stop, before exit costs. Totals add net R per ticket. They are neither dollar amounts nor account percentage returns. Drawdown measures declines in cumulative closed-ticket R and excludes floating losses.

## What the test found

The model takes M1 bounces in the direction of H1 and H4, using SMA25/50/100/200, a preceding 60-minute range, six closed hourly candles and the previous trading day's high and low. It can hold at most two independently protected tickets. A second entry requires a fresh signal and a winning first position. The [research plan](PLAN.md) fixed the rules before measuring these returns.

| Period and data | Trading days | Wins / closed | Net R | Max drawdown | Profit factor | Single-ticket net R |
|---|---:|---:|---:|---:|---:|---:|
| Sep 7 – Oct 30, M1 development | 40 | 66 / 142 | +5.36 | 12.33R | 1.07 | +1.71 |
| Nov 2 – Dec 3, M1 check | 24 | 31 / 77 | −9.60 | 12.52R | 0.79 | −11.76 |
| Dec 4 – 15, bid/ask ticks | 8 | 4 / 17 | −10.84 | 10.90R | 0.18 | −10.84 |
| Dec 4 – 15, M1 comparison | 8 | 4 / 17 | −10.55 | 10.61R | 0.19 | −10.55 |

The final two rows replay the same dates. They should never be added. The tick replay closed 12 tickets at the stop, five on time and none at the target. Seven buys lost 4.84R and ten sells lost 6.01R. The later M1 period included 25 buys for −8.34R and 52 sells for −1.26R.

**What happened at moving averages?** The table groups executed tickets by the first qualifying moving average and whether the candle also rejected horizontal support or resistance. These are descriptions of trades already taken. Removing one group would change subsequent opportunities and daily limits.

| Trigger | Development | Later M1 | Final ticks |
|---|---:|---:|---:|
| SMA100 alone | 30 trades, −3.40R | 24 trades, −3.63R | 2 trades, −2.11R |
| SMA200 alone | 32 trades, −2.22R | 12 trades, −1.58R | 4 trades, −0.86R |
| Horizontal only | 70 trades, +10.20R | 38 trades, −5.37R | 11 trades, −7.87R |
| Both level types | 10 trades, +0.79R | 3 trades, +0.98R | No trades |

The original observation that price often touches a moving average can be true even when trading the bounce loses money. Here the two slower moving averages on their own lost in all three periods. The small number of combined signals provides too little evidence to rely on. Median M1 ATR at entry was 2.00, 1.84 and 1.90 USD/oz across these three periods. Higher volatility alone did not explain which periods were profitable.

**Did adding positions help?** Nine development tickets and one later M1 ticket were additions. There were no additions in the tick check. Allowing a second ticket changed the complete development result by +3.65R and the later M1 result by +2.16R. The single-ticket replay recomputes daily limits and available entries from scratch. It provides a fairer comparison than deleting second tickets from a ledger.

## Selection and costs

Eight settings were compared on September and October only. The ranking maximized the worse of the two monthly averages per trading day. Ties favored smaller drawdown. The training winner required a rejection of SMA100, SMA200 or a horizontal level, aimed for up to 2R and exited after 15 minutes. Those settings stayed fixed during the later tests. The all-level version also admits standalone SMA25 and SMA50 signals.

| Eligible levels | Target | Time limit | Development net R | Development drawdown |
|---|---:|---:|---:|---:|
| All | 1.5R | 15 min | −12.40 | 19.55R |
| All | 1.5R | 30 min | −11.88 | 19.40R |
| All | 2R | 15 min | −8.76 | 19.15R |
| All | 2R | 30 min | −5.84 | 16.33R |
| Slower or horizontal | 1.5R | 15 min | −2.59 | 14.86R |
| Slower or horizontal | 1.5R | 30 min | −6.94 | 15.34R |
| Slower or horizontal | 2R | 15 min | +5.36 | 12.33R |
| Slower or horizontal | 2R | 30 min | +2.16 | 10.96R |

Minute replays assume a constant USD 0.22/oz spread from the available tick sample. The tick run uses the observed spread. Base costs add USD 0.10/oz adverse slippage per fill and USD 0.07/oz round-trip fees. These are assumptions carried over from earlier research. M1 opening gaps take priority, favorable gaps are capped at the target, and ambiguous intraminute touches use the stop first. Tick replays use chronological quotes. All cases ended flat.

| Two-ticket results | Spread only | Base costs | Double fees and slippage |
|---|---:|---:|---:|
| Development | +14.70R | +5.36R | −8.70R |
| Later M1 | −2.45R | −9.60R | −16.25R |
| Final ticks | −9.64R | −10.84R | −11.96R |

With a one-second entry delay the tick run lost 11.92R on 16 trades. A five-second delay lost 11.75R on 15 trades. Removing assumed fees and slippage still left losses in both later samples. This rules out lower execution costs alone as a fix for the tested period.

## Evidence and limits

- The terminal supplied 98,774 M1 bars, 1,880 H1 bars, 492 H4 bars and 82 D1 bars including warmup. The verifier reproduced the overlapping higher-timeframe candles and volumes from M1. All 43,200 scheduled entry minutes were covered. Broker labels were used directly. This avoids assuming a historical UTC offset but makes the session specific to this feed.
- The earlier capture supplied 3,710,032 ticks for eight broker dates. They reproduced all 11,022 matching M1 bid candles. Minute and tick results on the same dates were close. The rest of the history lacks recorded bid/ask paths.
- The later periods were reserved for this model after the development dates. Some underlying data was already examined in earlier V2 research. No part of this study is a prospective forward test. The replay omits account-specific lot rounding, margin, order rejections, disconnects, commissions outside the model and actual fills. Research unit risk per leg does not reproduce an equity curve.
- Both the EA and the optional indicator compiled with zero errors and warnings. A translated copy of the signal math agreed with Python across 43,200 decisions, including 629 buy and 1,341 sell setups before execution filters. An independent replay matched trade counts, wins, net R, drawdown and additions across all 44 recorded cases. Neither native testing nor visual chart inspection was performed. No trade was sent and no program was installed.
- The appropriate use is studying the levels and testing on separate data. [MT5 Strategy Tester](https://www.metatrader5.com/en/terminal/help/algotrading/testing) supports real ticks, delay simulation and later forward periods. The two-ticket design needs a [hedging account model](https://www.mql5.com/en/docs/constants/environment_state/accountinformation) without FIFO restrictions. The EA rejects real accounts and defaults to demo orders disabled.

## Reproduce offline

The [results file](results.json) contains the 16 development comparisons and 28 checks, all skipped-entry counts, cost scenarios, source digest and plan hash. The project scripts use private NumPy captures under `storage/app/private/signal-research`. The old tick archive and new M1 Swing archive are needed for the historical tests. Trade ledgers and reference frames stay there. Only aggregate results are distributed.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_m1_setups.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_replay_m1_swing.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/replay_m1_swing.py --fixtures
node scripts/research/verify_m1_swing.cjs storage/app/private/signal-research/m1-swing-2026-12-16/frames.json
node scripts/research/verify_m1_execution.cjs
```

The fixture command checks every positive setup and a sample of holds, 2,378 frames in total. A separate one-off check covered all decisions. The synthetic signal tests and execution mocks run without a terminal or historical quotes.
