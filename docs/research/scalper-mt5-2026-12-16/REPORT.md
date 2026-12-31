# RSI Gold Scalper V2 on the MT5 gold feed

16 December 2026 · XAUUSD-STDc · M5 signals · Offline simulation

**Keep V2 on demo. Neither proposed change earned a place in the trading strategy.** The original rules gained 5.81R over 31 trading days with immediate simulated entry. Waiting one minute produced a loss of 1.85R. All three versions lost money on the eight days for which MT5 supplied bid and ask ticks.

One R is the distance between the simulated entry fill and the initial stop, before fees. Net R includes modeled trading costs. R does not measure a percentage return on this account. Every result below is hypothetical.

## What changed in the experiments

The [study plan](PLAN.md) fixed the comparisons before returns were computed. [GoldLogic V2](../../../mt5/GoldLogic_RSI_Scalper_V2/README.md) uses an M5 SMA9/21 crossover, simple RSI14 confirmation and a price and slope filter on SMA200. Entries use weekday closes from 07:00 to before 17:00 UTC. A position normally stays open to its original swing/ATR stop or the full 1.5R target.

- **Time exit** closes any remaining position at the first quote after 60 minutes, including a quote exactly at the deadline.
- **Entry limits** keep the usual exits. They require a spread at most 5% of the planned stop distance, a 30-minute wait after an exit and at most three entries per UTC day.

### 3 November through 15 December, using one-minute bars

| Rules | Closed | Wins | Win rate | Net R | Profit factor | Max closed drawdown | Nov R | Dec R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original V2 | 48 | 22 | 45.83% | +5.81 | 1.22 | 6.19R | +5.25 | +0.56 |
| Time exit | 56 | 25 | 44.64% | −2.17 | 0.87 | 4.93R | −3.46 | +1.30 |
| Entry limits | 46 | 21 | 45.65% | +5.38 | 1.21 | 6.19R | +3.81 | +1.57 |

Original V2 generated 58 eligible signals. Nine arrived during another position and one failed the quote drift check. The longest run of losses was four. The largest weekly loss was 5.63R in the week beginning 7 December. About 90% of the total gain came from November. The median hold was 113 minutes, six trades crossed midnight UTC and the longest lasted 57 hours 45 minutes. Swaps could affect those results.

The time exit cut total holding time from 251.77 to 46.78 hours and reduced drawdown, but closed 39 trades on time and lost money overall. The entry limits skipped two opportunities via cooldown. Neither the spread threshold nor the daily cap rejected an additional trade in the primary simulation. The extra rules reduced net R without reducing drawdown.

### 4 through 15 December, using broker ticks

| Rules | Closed | Wins | Net R | Max closed drawdown | Same dates using one-minute bars |
|---|---:|---:|---:|---:|---:|
| Original V2 | 16 | 6 | −1.47 | 5.73R | −1.36R |
| Time exit | 16 | 7 | −0.58 | 3.89R | −0.57R |
| Entry limits | 15 | 6 | −0.46 | 5.73R | −0.35R |

The minute replay also lost on these dates. The much larger difference from the full-period result largely reflects which days were included. The tick sample overlaps the longer study and starts flat. It is too short to establish a repeatable advantage. Never add these results to the full-period totals.

## Why timing matters

The [app scheduler](../../../routes/console.php) runs the trading command once per minute. The [native EA](../../../mt5/GoldLogic_RSI_Scalper_V2/GoldLogic_RSI_Scalper_V2.mq5) evaluates on ticks. Actual latency was not observed. A single delayed attempt can cause the executable price to exceed the 0.1R drift limit, changing which trades are taken. The 60-second delay increased drift rejections from 1 to 19 out of 58 signals. A longer delay happened to perform better in the full sample, which makes timing an unreliable tuning target.

| Original V2 | Immediate | 1 second | 5 seconds | 60 seconds | 120 seconds |
|---|---:|---:|---:|---:|---:|
| Full M1 period | +5.81R | — | — | −1.85R | +1.91R |
| Eight broker tick days | −1.47R | −1.52R | −1.66R | −3.54R | −2.95R |

An [additional delay check](delay.json) reproduced all four archived baselines from the [previous study](../scalper-upgrade-2026-11-02/IMPLEMENTATION.md). With the daily cap and cooldown alone, June–August fell from +5.62R immediately to +0.18R at one minute and −6.28R at two minutes. September–October stayed positive at +14.72R, +5.75R and +10.05R respectively, with one position still open in each case. Those older histories use different providers and spread assumptions. They remain separate from this broker replay.

## Data, costs and limits

- The MT5 market data connection used the visible USD gold symbol. The terminal account differed from the configured demo account. No account switch, trade, pending order, trading permission change or deployment was performed. The [EA](../../../mt5/GoldLogic_RSI_Scalper_V2/GoldLogic_RSI_Scalper_V2.mq5) and [bridge](../../../mt5_bridge/terminal.py) retain their RSI real-account blocks.
- The latest quote label was about two hours ahead of the computer's UTC clock. Subtracting two hours fits the observed M5 clock and regular sessions. The historical offset is unconfirmed. The original full-period result changed to +2.26R with UTC+1 and +8.81R with UTC+3. The clock was selected from the feed observation before comparing returns.
- The evaluation used 42,432 M1 bars and 8,499 M5 bars after warmup. All 18,600 expected weekday entry minutes were present. The broker had shortened sessions on 26 and 27 November. No observations were invented during market closures. All captured M5 bid candles agreed with aggregated M1 candles.
- Tick synchronization returned no quotes for earlier dates despite another request. The eight available broker dates contained 3,710,032 quotes. They reproduced 11,022 M1 bid candles exactly. Starting at 00:00 UTC on 4 December left 3,697,737 ticks through 21:57:59 UTC on 15 December. The comparison ends before the next broker day. Quote spreads ranged from USD 0.21 to 0.29 per ounce, with a median of 0.22.
- The longer replay uses that median as a fixed ask markup. [MetaQuotes explains](https://www.metatrader5.com/en/terminal/help/trading_advanced/price_data) that the M1 spread field represents the minimum during a minute. The opening quote could have been more expensive. A constant 0.29 markup still produced +5.73R for immediate V2. Tick runs use the actual recorded bid and ask.
- Base costs add USD 0.10 per ounce of adverse slippage per fill and a USD 0.07 round-trip fee per ounce. Doubling both while keeping the spread unchanged yielded +4.86R for immediate V2 on M1 and −1.75R on ticks. With the spread alone, these were +6.77R and −1.18R. Fees and slippage are assumptions carried from the earlier study.
- The PHP V2 evaluator uses 203 completed active M5 bars. Each entry attempt uses the first quote at or after its scheduled time, expires at 180 seconds and faces the prefill drift check. Buy entries use ask and sell entries use bid. Exits use the opposite side. Stops round outward and targets inward on the 0.01 grid. The replay uses the current 0.20 minimum distance, fills adverse stop gaps at the first quote and caps favorable gaps at the target before slippage. M1 ties favor the stop. M1 hold times and cooldowns use exit-minute timestamps. There were no open positions at the end of any of the 48 new runs.
- This is a price simulation with one position at a time. It omits financing, account sizing, margin and minimum lots, floating drawdowns, quote changes during order checks, rejected orders and account-level risk controls. The two controller limits used here approximate an otherwise idle account. Leveraged products can magnify losses and financing costs, as [ASIC explains](https://www.asic.gov.au/about-asic/news-centre/find-a-media-release/2026-releases/26-004mr-asic-secures-nearly-40-million-in-refunds-to-investors-and-drives-change-after-cfd-sector-falls-short).

## Decision and verification

Neither candidate improved the full-period base return, and both lost on the available ticks. Keep the original rules frozen for independent demo evaluation. The next useful evidence is a longer broker tick record and a [native Strategy Tester run with real ticks and realistic delays](https://www.metatrader5.com/en/terminal/help/algotrading/testing), followed by a separate demo forward test. Compare decision and fill timestamps, rejected signals, commissions, swaps and floating equity. This study did not run the native tester or place demo trades. No profit is guaranteed.

The [48 new cases and data hashes](results.json) use the private local archive. An independent calculation matched all three baseline totals for the full M1 sample, matched M1 dates and ticks. The translated MQL calculation check matched 1,760 archived frames. It does not verify native trade execution.

From the repository root on this Windows installation, the following commands work offline with the existing private archives, project Python environment, PHP, Composer dependencies and Node. The replay scripts regenerate the aggregate reports.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_scalper_replay.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/scalper_replay.py
node scripts/research/scalper_delay.cjs
node scripts/research/verify_mt5_scalper.cjs
& vendor/bin/pest.bat tests/Unit/Mt5V2PlansTest.php tests/Unit/RsiGoldScalperV2StrategyTest.php tests/Unit/RsiScalperMinuteBacktesterTest.php tests/Feature/RsiScalperDemoExecutionTest.php tests/Feature/RsiScalperUpgradeLiveTest.php
```

The [capture utility](../../../scripts/research/capture_scalper_mt5.py) was used separately with `--terminal` pointing to the running MT5 executable and `--ticks`. It reads market history into ignored private storage. It skips existing files, including empty tick days. Recapturing from a different terminal or feed can change available history. No raw quotes, account numbers or credentials are included in the report.
