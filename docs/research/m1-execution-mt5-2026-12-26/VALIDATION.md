# MT5 verification and demo preparation

## Status on December 26, 2026

The running terminal supplied historical XAUUSD-STDc data only. It remained signed in to the same installation. No account was switched, no credentials were transferred and no orders were placed. A separate signed-in demo terminal is unavailable. No background collector, EA or scheduled job was installed.

The isolated test used MetaTrader build 6410, a fresh portable profile, local agents only, the 1.08 Trial 07 control and the [zero-delay December 4–16 configuration](native/Trial07-20261204-16-0ms.ini). The local journal reported “tester not started because the account is not specified”. It exited with code −1000012353 before creating a report. An empty portable profile cannot supply a broker login. There is no native performance result for any variant. Repeating this attempt with another delay cannot resolve the missing account.

The packaged 1.09 expert compiled with zero errors and zero warnings. It adds E06 and E09, with a default of 0 that keeps the previous rules. It refuses execution outside Strategy Tester. The offline execution mock passed 3,290 assertions, including both sides of the 1.5 ATR threshold and protection checks. The selected Python suites passed 84 tests. Both controls reproduced the previous 231-session trades, net and drawdown and the eight-session first-quote results. The tests include a stop move check to ensure E07 actually ratchets, strict limit penetration and stop gaps. None substitutes for real broker execution.

## Native test matrix

Use a separate configured broker demo profile with the exact symbol and contract. The 32 [startup configurations](https://www.metatrader5.com/en/terminal/help/start_advanced/start) span Trial 07, Momentum 09, E06 and E09, two periods and four execution delays. They use real-tick mode 4 with $1,000 USD, 1:500 leverage on M1. They include automatic terminal shutdown. Keep these files away from the live installation. For interactive use, copy the settings into [Strategy Tester](https://www.metatrader5.com/en/terminal/help/algotrading/testing) and reset Inputs before loading a preset. Validate the following in any future report.

1. Check the tester's actual dates, real tick coverage, available candle warmup and any missing history. A requested model alone does not verify recorded tick coverage.
2. Check non-FIFO hedging, one ounce per lot, 0.01 price increments, 0.01 lot increments, and a minimum stop distance of 0.20. Verify currency conversion, commissions and fill behavior separately. The EA reserves fees in sizing and cannot set actual broker charges.
3. Compare ticket direction, first entry timestamp, filled price, size, SL, TP, reason for exit and daily stop count. Reconcile partial or rejected fills. Keep date and cost assumptions fixed between runs.
4. Keep historical native results separate from subsequent demo observations. Record any changes before evaluating further days.

## Read-only demo observation

The project helper `scripts/research/m1_demo_observe.py` attaches only to a specified running Windows terminal. It blocks SDK child processes and rejects real, unverified or changed sessions. It requires the same visible broker symbol and captures completed sessions only after a newer D1 bar exists. It can neither place trades nor measure real order latency. It retains the previous 35 calendar days of warmup candles and verifies the bid path and volume against the broker candles. Synthetic end-to-end checks passed, including a two-day observation with no signals.

The commands below run in the project workspace with the existing Python environment. Replace the example path and dates with a separate running demo installation and closed broker sessions. Repeat `--day` for each consecutive trading session. No credentials are needed by the script. Each capture and replay writes a new directory under the project's private storage. The release ZIP contains the expert, presets and evidence. The project scripts and private price history remain in the workspace.

```powershell
$python = 'mt5_bridge\.venv\Scripts\python.exe'
$demo = 'D:\MT5-Demo\terminal64.exe'
$folder = & $python -B scripts/research/m1_demo_observe.py --terminal $demo --day 2027-01-05 --day 2027-01-06
if ($LASTEXITCODE -ne 0) { throw 'Capture failed' }
& $python -B scripts/research/m1_demo_observe.py --verify $folder
if ($LASTEXITCODE -ne 0) { throw 'Verification failed' }
& $python -B scripts/research/m1_execution_study.py --demo $folder
```

## Reproduce the archived checks in this workspace

These use the pinned local inputs. No terminal connection is needed.

```powershell
$python = 'mt5_bridge\.venv\Scripts\python.exe'
& $python -B scripts/research/m1_execution_study.py
& $python -B scripts/research/m1_execution_2025.py
& $python -B scripts/research/m1_execution_dashboard.py
& $python -B scripts/research/test_m1_execution_study.py
& $python -B scripts/research/test_m1_passive.py
& $python -B scripts/research/test_m1_demo_observe.py
node scripts/research/verify_m1_execution.cjs --evidence
```
