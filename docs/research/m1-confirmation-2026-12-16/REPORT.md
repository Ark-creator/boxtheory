# Ten M1 gold trials with confirmation candles

16 December 2026 · XAUUSD-STDc · Offline simulations

**Trial 10 led development and failed validation. Keep it out of real-money trading.** It gained 22.32R on the September–November data used to change the rules. Only one of ten December trades won. Both the quieter pullback model and the higher-volatility reversal model lost on that later period. Losses also appeared on the July–August data from a different source.

R is the simulated fill-to-stop distance for each ticket before exit costs. Net R includes modeled slippage and fees. It is not an account percentage or cash return. Drawdown below measures declines in cumulative closed-ticket R and excludes floating losses.

## Ten changes and what each taught us

Every row below uses the same 61 trading days from September 7 through November 30, a fixed USD 0.22/oz spread, up to two positions and a 15-minute holding limit. Base costs add USD 0.10/oz of adverse slippage on each fill and USD 0.07/oz in round-trip fees. Stress doubles slippage and fees while keeping the spread unchanged.

| Trial | Change and lesson | Trades | Net R | Stress R | Drawdown R |
|---|---|---:|---:|---:|---:|
| Control | Original M1 Swing gave up its September and October gains in November. | 214 | −0.19 | −20.54 | 12.33 |
| 1 | Wait for a close beyond the rejection candle. Fewer entries still led to deeper losses, especially on buys. | 157 | −6.65 | −19.93 | 26.54 |
| 2 | Require a sweep of a prior 20-minute extreme, a reclaim and a follow-through close. Both directions lost. | 164 | −26.49 | −36.10 | 36.10 |
| 3 | Switch to following a 30-minute breakout after a retest. Only two tickets reached target and 30 timed out. | 59 | −22.09 | −24.76 | 22.35 |
| 4 | Trade a failed breakout in reverse and lower the target from 2R to 1.5R. Losses narrowed. The two changes cannot be isolated from each other here. | 160 | −4.00 | −17.69 | 12.23 |
| 5 | Add a simple RSI14 extreme of 70 or 30 on the breakout. It cut opportunities and worsened the base result. | 127 | −6.04 | −15.75 | 11.61 |
| 6 | Replace RSI with a minimum M1 ATR of USD 2. All three base months gained, but costs erased the total under stress. | 105 | +5.44 | −1.48 | 4.71 |
| 7 | Combine trial 6 with trial 1 pullbacks below the ATR threshold. The gain rose, but nearly all of it came from sells. | 170 | +19.11 | +5.81 | 8.77 |
| 8 | Restrict both approaches to 14:00–19:00. October turned negative and drawdown grew. | 110 | +11.28 | +3.68 | 11.30 |
| 9 | Restore earlier quiet pullbacks, keeping reversals in the afternoon. Buys recovered, but quiet horizontal-only entries lost 2.96R. | 153 | +21.40 | +9.42 | 9.52 |
| 10 | Require the quiet setup to reject SMA100 or SMA200. Removing horizontal-only entries improved the result and reduced drawdown. | 116 | +22.32 | +13.81 | 6.45 |

The volatility split and session filter came from inspecting earlier development trades. For example, trial 1 did better below USD 2 ATR, while trial 4 did better above it. Each revision replayed the full sequence so that rejected trades freed capacity for later setups. The development results reflect these repeated choices. Five positive rows do not constitute five independent confirmations.

### Selection

The [plan](PLAN.md) fixed the evaluation method before trial 1. Every revision passed the minimum activity screens. The ranking used the worst monthly net R per trading day across both cost cases, then higher base net R, lower drawdown and earlier trial. The [frozen selection](selection.json) chose trial 10 before evaluating the separate samples. Its worst month was still negative under stress at −0.62R for October, or −0.028R per trading day.

Trial 10 recorded 62 wins from 116 development tickets across 37 active days. Its profit factor was 1.43. Removing the best active day left +19.29R. September contributed +10.29R, October +1.92R and November +10.11R. Buys earned 9.39R and sells earned 12.93R.

## What happened after the rules were fixed

| Sample | Original net R | Trial 10 wins / closed | Net R | Stress R | Spread alone R | Drawdown R |
|---|---:|---:|---:|---:|---:|---:|
| December 1–15 broker M1 | −14.60 | 1 / 10 | −6.02 | −6.54 | −5.47 | 6.02 |
| December 4–15 recorded ticks | −10.84 | 1 / 7 | −3.16 | −3.58 | −2.72 | 3.16 |
| Same tick dates on M1 | −10.55 | 1 / 7 | −3.12 | −3.54 | −2.67 | 3.12 |
| July–August earlier provider M1 | −13.99 | 13 / 45 | −16.01 | −18.30 | −13.60 | 18.32 |

The three December rows overlap. Never add them together. The earlier provider uses a different price source and clock proxy. The old M1 study had examined December for a different version, and older RSI work had examined July–August. These checks were excluded from this round's selection but are retrospective.

| Combined strategy component | Sep–Nov development | Dec 1–15 M1 | Dec 4–15 ticks | July–August provider |
|---|---:|---:|---:|---:|
| Lower ATR, confirmed SMA pullback | 32 trades, +13.49R | 5 trades, −2.68R | 4 trades, −1.67R | 10 trades, −2.44R |
| Higher ATR, failed breakout reversal | 84 trades, +8.83R | 5 trades, −3.34R | 3 trades, −1.50R | 35 trades, −13.56R |

**Multiple entries.** The strategy still supports two same-direction tickets after separate confirmed setups. No broker trade satisfied the second-entry rules while the first was open. Allowing the second ticket improved none of the selected broker totals. The other feed had one addition, which lost 1.04R. Running that sample with a single ticket gave −14.97R.

**Execution timing.** With observed spreads, waiting one second gave −4.10R on five trades. Waiting five seconds gave −3.07R on six trades. The immediate tick sample was smaller than the ten trades required by the plan. All separate checks lost even after removing the assumed slippage and commissions. No benefit from changing the fee estimate alone can be inferred.

**Decision.** The [validation results](validation.json) fail the profitability and trade-count checks. The December losses were smaller than the control's losses, yet the reversal pattern also performed worse on the separate provider. Neither result supports committing capital. A separate [native Strategy Tester evaluation](https://www.metatrader5.com/en/terminal/help/algotrading/testing) and new demo observations would be needed to assess any future version.

## Data, verification and reproduction

The broker archive has 98,774 M1 bars, separate completed H1/H4/D1 histories and 3,710,032 quotes on eight broker dates. The provider test used 60,720 active July–August minutes, higher-timeframe warmup from June, an assumed UTC+3 calendar and a USD 0.37/oz spread. The provider's executable bid/ask and holiday schedule are unverified. The research uses unit risk and models one position per ticket. Actual lot constraints, margin, rejected trades, broker latency and partial fills are outside the replay.

The revised EA compiled with zero errors and warnings. A translated copy of the MQL signal logic agreed with Python on 43,200 broker decisions and 26,400 provider decisions. Independent calculations matched the selected strategy's 22 execution checks. The native EA has not been run on a trading account or in Strategy Tester. No terminal configuration changes or orders were made.

From the repository root with the private archives and project Python environment present, these commands check the study. The first command recomputes development, compares it with the existing selection and reruns the frozen evaluation. The fixture and price files stay under ignored private storage.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_trials.py --freeze --validate --fixtures
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_m1_trials.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_m1_setups.py
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_replay_m1_swing.py
node scripts/research/verify_m1_confirm.cjs storage/app/private/signal-research/m1-confirmation-2026-12-16/confirmation.json
node scripts/research/verify_m1_confirm.cjs storage/app/private/signal-research/m1-confirmation-2026-12-16/transfer.json
node scripts/research/verify_m1_execution.cjs --confirm
```
