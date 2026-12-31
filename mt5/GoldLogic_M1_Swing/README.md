# GoldLogic M1 Swing for MT5

**Experimental. The later broker tests lost money. Keep this build in Strategy Tester.** Real accounts are blocked in the robot and demo orders are disabled by default. The chart indicator can be used independently and contains no trading functions.

## View the chart

1. Open **File → Open Data Folder** in MT5. In the ZIP, the chart files are under `MQL5/Indicators`. Copy `GoldLogic_M1_Levels.ex5` into the matching Indicators folder. The .mq5 source can also be compiled with MetaEditor.
2. Refresh Indicators in Navigator and open your broker's bid-based USD gold chart on **M1**. The test feed used `XAUUSD-STDc`.
3. Attach **GoldLogic_M1_Levels** from Indicators. Leave automated trading off. Hover or use the Data Window to inspect a completed bar. The current forming candle is blank by design.

| Chart line | Meaning |
|---|---|
| Sky blue, violet, blue, orange | M1 simple moving averages of 25, 50, 100 and 200 closes |
| Dotted green and red | Lowest low and highest high of the 60 M1 bars before the signal candle |
| Dashed green and red | Range of the last six completed H1 bars |
| Dash-dot green and red | Previous completed trading day's low and high |

The higher levels can be hidden via `InpShowH1` and `InpShowD1`. Allow time to load history. The indicator displays levels throughout the day, including periods when the robot skips entries. A touch by itself does not qualify for an order.

## Test the robot

The EA in `MQL5/Experts/GoldLogic_M1_Swing` is separate. Copy that folder to the matching Experts directory. The two .mqh files must remain beside the EA source if compiling. Use **Ctrl+R** to open Strategy Tester and select **GoldLogic_M1_Swing**, the broker's gold symbol and **M1**. Select **Every tick based on real ticks** and use a hedging test environment where positions can be closed individually without a FIFO restriction. A netting environment will fail initialization. Set realistic testing commissions, deposit, leverage, swap and delays. Inspect the Journal, history quality and every rejected entry. See the [MT5 tester documentation](https://www.metatrader5.com/en/terminal/help/algotrading/testing).

The study sessions use **broker chart time**. The EA requires 200 consecutive completed M1 bars, 50 H1 bars, 25 H4 bars and the previous D1 bar. Entries run on weekdays from 09:00 to before 19:00. A fresh signal can be attempted once in the first ten seconds after a minute closes. A late, stale or changed quote can cause a skip. A spread over 12% of stop distance, excessive price drift or insufficient room before opposing support or resistance also blocks entry.

Both directions require agreement between H1 and H4. The candle must test a level and close back toward the prevailing trend. The initial stop uses the wider of 1.2 ATR or the five-minute swing with a 0.25 ATR buffer. ATR here is a simple 14-bar mean of true ranges. Each ticket gets its own stop and target. The EA requests an exit at the holding limit or 19:30, whichever comes first, on the first available tick. These exits require a running terminal, connection and successful execution.

| Input | Default | Effect |
|---|---:|---|
| `InpAllowDemoOrders` | false | Keeps the EA off demo charts unless explicitly enabled. Strategy Tester works with false. Real-account trading stays blocked. |
| `InpSlowLevels` | true | Require SMA100, SMA200 or a horizontal rejection. False also admits SMA25 and SMA50 alone. H1 uses 25 and 50 in both modes. |
| `InpTargetR` | 2.0 | Maximum target in units of initial quote risk. Also accepts 1.5. Opposing levels can shorten the target or block the trade. |
| `InpMinutes` | 15 | Exit from the entry minute after 15 or 30 minutes |
| `InpMaxTickets` | 2 | One or two separate positions in the same direction |
| `InpRiskPercent` | 0.10 | Planned equity risk per ticket, capped at 0.25%. The default plans about 0.20% combined at two fills. Gaps and costs can exceed the estimate. |
| `InpCommissionPerLotRoundTurn` | 0 | Sizing reserve per lot in account currency. Actual tester charges must be configured separately. |
| `InpDeviationPoints` | 10 | Requested deviation and sizing reserve in broker points |
| `InpMagic` | 2612161 | Unique EA identifier. Use one instance and do not share this number with other robots. |

A second entry requires a fresh setup at least three entry minutes later and an existing position ahead by at least 0.25R on the executable side. The EA never adds to a losing position or holds a buy and sell together. It skips the exit minute and blocks new trades after eight entries or three losing exits on the broker day. These gates apply to this EA and symbol. Other positions on the symbol and pending orders block entries.

If the EA reports an uncertain order status, partial fill, or missing protection, inspect the Journal and outstanding positions before any restart. Entry halts are in memory. After restart the EA checks inherited brackets for validity but cannot verify their original prices against a previous run. Existing timer exits require an active EA. No overnight or news protection is guaranteed.

Both builds compiled with zero errors and warnings. Signal arithmetic, trade management and research results were checked offline. Native Strategy Tester execution, chart rendering and demo fills have not been verified. Neither program is installed automatically.
