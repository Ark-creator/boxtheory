# Prospective demo comparison

**Pending as of December 27, 2026.** The scan found zero eligible saved demo sessions. The first eligible broker date is December 28, 2026. Historical quotes end on December 24. This investigation has no forward return to report.

The [settings lock](forward-lock.json) was created at 10:32:41 UTC on December 27 after [selection](selection.csv). Its canonical SHA-256 is `9f81c3590b1db0a1fb2f18ca7d5f873650caad813b03cbb37412f954e3a77cdb`. Keep this value and the lock with the original study. The checker verifies the selected rule, source file hashes, selection file, contract, account assumptions and replay settings. It uses Python 3.14 and NumPy 2.5.4. Source text hashes normalize line endings. The selection file hash covers its exact bytes.

## Comparing the same prices

All four models start with $1,000 and modeled 1:500 leverage. Planned risk is capped at 3.5% per ticket, 4% combined and 4% per day. Gross exposure is limited to 4× at submission. Actual losses can exceed planned risk.

| Frozen account | Role |
|---|---|
| J18-P35 | Adaptive exits on the original capped entries |
| J12D1-P35 | U04 with the same gross exposure cap |
| G15D4-P35 | Adaptive sizing without the two-candle entry requirement |
| K03-P35 | Selected J18 filter for trading costs and conflicting signals |

Use the first **21 and 42 complete sessions** in chronological order. Keep the original start and supply all archives cumulatively. At 42 sessions the checker reconstructs the original 21-session comparison and verifies that all earlier fills, exits, quantities and trade profits still match. The second half carries forward the first half’s balance and trading history. Quiet days count. Later sessions do not shift either checkpoint.

Each replay uses the saved bid and ask. Cost setting 1 applies $0.10 adverse movement per fill and $0.07 round trip per ounce. Setting 2 doubles those two costs. Main timing models a 150 ms check and 250 ms transmission. Each account also runs on the same 64 seeded delay sequences, with 50–300 ms checks and 100–500 ms transmission. A refreshed order has zero additional check delay. These schedules share the same quotes and cannot estimate the probability of future profit.

## Run offline

From the project root, check the lock and the default archive at `storage/app/private/signal-research/m1-demo-observe`.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_j18guard_forward.py
```

To score all reached checkpoints, run the following command. The program prints JSON locally. No capture, terminal connection, SDK import or order submission is part of this workflow.

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/m1_j18guard_forward.py --replay
```

For local archives elsewhere, append `--demo` followed by all complete capture folder paths. Inputs use the existing version 1 demo archive format. Each folder contains `manifest.json`, `warmup.npy`, `daily.npy` and one dated NPZ per session. Preserve the full chain, including losing and inactive days.

- The manifest must identify a demo capture of XAUUSD-STDc on the exact frozen contract. Capture time must be after the freeze and no later than the check. A later broker daily candle must confirm the last session closed.
- The default scan skips unfinished folders and entirely pre-freeze batches. A batch straddling the cutoff fails validation. Warmup history may predate the cutoff and never contributes to profit.
- The existing archive verifier checks file hashes, timestamp order, prices, volumes, timeframe agreement and tick-to-minute reconciliation. The forward loader rejects duplicate dates, missing broker sessions detected by overlapping 35-day warmups, revised prices and incomplete coverage of the 600 decision minutes per session.
- Use trustworthy, unmodified saved captures. Checksums detect changes relative to a manifest. They cannot authenticate the broker or establish that an earlier capture was never withheld. Keep the first day, manifest digests and JSON output for comparison with the next run.

The status is `pending` without eligible captures, `collecting` before day 21, `ready` when a checkpoint is available, and `replayed` after scoring. An invalid lock or invalid input stops the run. Do not replace the original lock or reset the observation period after a loss.

Review net USD, maximum equity drawdown, number of trades and active days, worst ticket return, gross exposure and peak flat balance. A $4,000 peak flat balance means the target was reached with no open positions. At day 42 compare both halves and the variable-delay results, including inactive runs. A favorable comparison on this sample cannot establish future profitability.

## Offline verification

```powershell
& mt5_bridge/.venv/Scripts/python.exe -B scripts/research/test_m1_j18guard_forward.py -v
```

Synthetic 42-session archives exercise date, lock, duplicate, checksum and continuity checks. A separate in-memory rehearsal on 6,416,280 historical quotes reproduced net, drawdown, trade count and peak gross exposure for all eight main-timing rows at the two cost levels in [the fixed replay](quotes/fixed.csv). The rehearsal contributed zero forward sessions.
