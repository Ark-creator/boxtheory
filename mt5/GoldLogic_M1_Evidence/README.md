# GoldLogic M1 Evidence 1.10 · MT5 broker history only

**Strategy Tester only. No strategy qualified for live use.** Open `results/index.html` in the extracted package to compare entries on 15 sessions of XAUUSD-STDc quotes. See `results/REPORT.md` for the 231-session candle history, separate 2025 check, timing and costs. The native tester needed an account in the isolated profile, so these results all come from offline Python replays. The expert refuses live and demo chart execution.

Version 1.10 adds the L21 research preset alongside the four comparison strategies. L21 was selected using February–June 2026 only. It subsequently failed the earlier-history and quote checks. The other 29 new variations are Python experiments only. Reset Inputs before loading each preset, especially an older preset without the execution study field. SwingOverlap remains the default.

| Preset | InpExecutionStudy | Behavior |
|---|---:|---|
| Round19-Trial07.set | 0 | Regular Covered entries and a 4R target cap |
| Round19-Momentum09.set | 0 | Confirmed breakouts and additions at 0.50R net open profit |
| Round19-E06.set | 6 | As Momentum 09, with an extra 0.15 ATR stop buffer and a 3R target cap when the completed M1 candle spans at least 1.5 ATR |
| Round19-E09.set | 9 | As Momentum 09, with entries restricted to 14:00–18:59 broker time |
| Round19-L21.set | 21 | As E06, requiring each existing position to have 0.25R net profit before any new same-direction addition |

## Run a comparison

1. Extract the ZIP. In MT5 choose **File → Open Data Folder**. Copy `MQL5/Experts/GoldLogic_M1_Evidence` into the corresponding Experts directory. Keep the source, seven headers and compiled expert together. Refresh Navigator.
2. Select **GoldLogic_M1_Evidence** version **1.10** in Strategy Tester on the separate broker demo installation. Use a non-delayed bid-based gold/USD M1 symbol and a non-FIFO hedging account. The expert checks `ACCOUNT_HEDGE_ALLOWED` before accepting an opposite position. If the account disables it, the Journal warns on startup and same-direction entries can still run. [MetaTrader position accounting](https://www.metatrader5.com/en/terminal/help/trading/general_concept) and [account flags](https://www.mql5.com/en/docs/constants/environment_state/accountinformation) explain the distinction.
3. Use [Every tick based on real ticks](https://www.metatrader5.com/en/terminal/help/algotrading/testing) when available. The study used XAUUSD-STDc, one ounce per lot, 0.01 lot steps, 1:500 leverage and $1,000 USD equivalent (100,000 USC). Set tester costs separately. The deviation and fee inputs reserve costs in sizing. They do not set the realized costs.
4. Reset **Inputs**, load the preset and check the policy, momentum, execution study, add threshold, risk, target, time limit and slots in the Journal. Start with Trial 07 and Momentum 09. Compare E06, E09 and L21 with identical test conditions. Use December 4 to December 16 and December 16 to December 25, 2026, with the end dates excluded. Repeat at 0, 250, 500 and 1,000 ms of order execution delay. Keep local agents only. Check history coverage, symbol specifications and the tester report before comparing outcomes.
5. The INIs in `results/native` are for a dedicated portable test profile only. They include automatic terminal shutdown. Never pass them to a running or live installation. The isolated startup check required a configured account. No credentials are included.

## Momentum presets

Load `Round19-Momentum01.set` through `Round19-Momentum10.set` by the number below. `Round19-WinnersOnly.set` isolates the change to a 0.50R add requirement on the previous Trial 07 entries, without introducing momentum signals.

| Momentum trial | Extra signal | Minimum gain to add | Maximum duration and target |
|---|---|---|---|
| 01 | Only 30-minute breakouts | Cover costs | 60 min, 4R |
| 02 | Regular entries plus 30-minute breakouts | Cover costs | 60 min, 4R |
| 03 | As 02 with completed M5 and M15 confirmation | Cover costs | 60 min, 4R |
| 04 | Require a second M1 close beyond the breakout candle | Cover costs | 60 min, 4R |
| 05 | Original entries only | Cover costs | 90 min, 5R |
| 06 | 30-minute breakouts as adds only | 0.50R | 60 min, 4R |
| 07 | As 06 | 1.00R | 60 min, 4R |
| 08 | 10-minute breakouts as adds only | 0.50R | 60 min, 4R |
| 09 | As 03 | 0.50R | 60 min, 4R |
| 10 | As 03 | 0.50R | 90 min, 5R |

`InpMomentum` selects the extra signal. Use 0 to disable it, 1 for breakouts alone, 2 to supplement regular entries, 3 for M5 and M15 agreement, 4 for a second confirmation candle, and 5 or 6 for additions on 30- or 10-minute breaks. The last completed breakout candle must extend at least 0.10 ATR beyond the prior channel, have a body at least 0.75 ATR in the direction of the H1 and H4 trend and close in the outer quarter of its range. In combined trials, regular setups get priority.

With `InpAddR` above zero, every open strategy position must face the proposed direction and individually show the required net profit after reserving exit slippage and fees. At 0.50R, a ticket with a $5 planned stop must show at least $2.50 net before another trade qualifies. With zero, the Covered policy permits opposite signals and requires open same-side trades to cover costs. The 90-minute limit, 5R cap, momentum and gain settings require Baseline19 and Covered.

## Earlier entry and holding trials from version 1.07

Use `Round19-Trial01.set` through `Round19-Trial10.set`. Each uses Covered with no group exit. The original entries allow regular buys and sells. Additional same-side trades must cover remaining expenses. No automatic opposite order is placed.

| Trial | Extra condition | Minutes | Profit target cap |
|---|---|---:|---:|
| 01 | Confirmation candle body at least 0.5 ATR and close in outer quarter | 30 | 3R |
| 02 | Last fully closed M5 agrees | 30 | 3R |
| 03 | SMA25 above SMA50 for a buy or below it for a sell | 30 | 3R |
| 04 | Estimated trading cost at most 12% of planned stop loss | 30 | 3R |
| 05 | Net upside at least twice planned loss | 30 | 3R |
| 06 | Unchanged entries | 60 | 3R |
| 07 | Unchanged entries | 60 | 4R |
| 08 | As 04 | 60 | 4R |
| 09 | As 05 | 60 | 4R |
| 10 | Both 02 and 04 | 60 | 4R |

`InpEntryFilter` adds the values 1 for body, 2 for M5, 4 for SMA direction, 8 for the cost limit and 16 for net room. Zero disables the extra checks. For quote filters the reserve is two deviations plus the fee. Spread is already part of the quote-to-stop distance. The numerator of the cost share includes the spread. Actual costs in Strategy Tester depend on the configured symbol and execution assumptions.

## Reference presets

| Preset | Entry behavior |
|---|---|
| `Round19-SwingOverlap-10.set` (default) | Accept regular signals independently. While a trade is open, a confirmed reversal can open the other direction. |
| `Round19-Independent-10.set` | Accept independent regular signals, even when another trade is losing. |
| `Round19-Covered-10.set` | Accept opposite regular signals. An additional trade in the same direction requires each existing trade in that direction to cover estimated exit costs. |
| `Round19-Classic-10.set` | Original three-minute separation, one direction at a time, and at least 0.25R open gain on every ticket before adding. |

The same four preset names without `-10` retain four slots and eight entries per day. The remaining five presets reproduce earlier Classic settings. In particular, `Round19.set` is the old 2% risk, 2R, two-slot setup.

## Earlier hedge and group experiments from version 1.06

| Test | Preset | Hedge condition | Group target |
|---|---|---|---:|
| 01 | `Round19-Covered-Group-10.set` | Regular Covered entries | 0.25R |
| 02 | `Round19-SwingOverlap-Group-10.set` | SwingOverlap entries | 0.25R |
| 03 | `Round19-SingleHedge-10.set` | Either profit or loss | Off |
| 04 | `Round19-LossHedge-10.set` | Each open trade down at least 0.50R | Off |
| 05 | `Round19-LossHedge-Group-10.set` | As 04 | 0.25R |
| 06 | `Round19-Selective-10.set` | Each open trade up at least 0.50R | Off |
| 07 | `Round19-Selective-Group-10.set` | As 06 | 0.25R |
| 08 | `Round19-Selective-Group50-10.set` | As 06 | 0.50R |
| 09 | `Round19-Selective-Group100-10.set` | As 06 | 1.00R |
| 10 | `Round19-StrongAdd-Group-10.set` | As 06, same-side adds also require 0.50R gain | 0.25R |

Tests 03–10 accept one opposite trade against a one-direction group, only upon a confirmed setup. They block further entries while both directions are present. A regular same-direction add requires all open positions to cover remaining costs. Test 10 raises that minimum. Each ticket is sized independently. Its volume may exceed the opposite trade's volume.

`InpGroupR` is off at 0. With a positive setting the expert checks at least two open strategy tickets together at the first quote per minute, after mandatory exits. It estimates net open profit at executable bid and ask prices, reserving the fee and one exit deviation. A ticket's R in this check is its fill-to-stop loss plus the same reserve. A group with $10 of total risk triggers at $2.50 net under 0.25R. Previously closed positions are excluded. This works for same-direction and mixed groups.

The expert closes each ticket separately, retries outstanding closes and blocks entry during liquidation. Individual losing exits count toward the three-loss limit. The actual group profit can fall below the trigger estimate because quotes and execution costs can change.

## Entry and exit rules

A buy reversal needs a bullish M1 close above the previous bearish candle's high. A sell reversal needs a bearish M1 close below the previous bullish candle's low. These extra entries require a protected opposite position. A regular setup takes priority, including if execution is subsequently rejected. The base entry menu also supports LocalRange15 and Study9. SwingOverlap and the four hedge policies support the extra reversal rule.

Each policy admits at most one fresh entry per M1 candle in the first ten seconds of that minute, 09:00–18:59 broker time. The expert checks that pending orders, open tickets and deal history agree. It skips a minute containing an exit and stops entering after three losing exits or ten openings per day in the new presets. The daily entry limit is the larger of eight and `InpMaxTickets`. Closing a ticket releases a slot and leaves the daily entry count unchanged. Every ticket must have its own protective stop and target. Unrelated same-symbol positions block new entries.

The budget is the risk percentage of the lower of balance and equity per ticket. Ten 0.50% budgets total roughly 5%, or $50 at a constant $1,000 balance and equity. Rounding, changing equity, price gaps and fills affect realized losses. The structural stop uses the wider of 1.2 ATR and the five-minute swing plus 0.25 ATR. The target is capped at two, three, four or five times the quote-to-stop distance, shortened before support or resistance. Expiry is 30, 60 or 90 minutes after entry as configured, or 19:30, whichever comes first.

The tester excludes live and demo charts outside Strategy Tester. The results are offline simulations. Compilation and mock tests do not establish actual MT5 fills.
