# Reproducing the offline gold comparison

The ZIP contains reports and results. Extract it and open `index.html` locally. The dashboard embeds the comparison data. Its document links require the accompanying files. The existing project workspace holds the Python research scripts, the local virtual environment, earlier benchmark studies and the MT5 archives needed to rerun. Raw broker data is excluded from the package.

Use PowerShell from the project root. These commands regenerate the study results. Neither a terminal connection nor account credentials are needed.

```powershell
$python = "mt5_bridge/.venv/Scripts/python.exe"
& $python -B scripts/research/m1_frontier_history.py select
& $python -B scripts/research/m1_frontier_history.py score
& $python -B scripts/research/m1_frontier_paths.py windows --workers 7
& $python -B scripts/research/m1_frontier_paths.py scenarios --workers 10
& $python -B scripts/research/m1_frontier_quotes.py
& $python -B scripts/research/m1_frontier_gap.py
& $python -B scripts/research/m1_frontier_checks.py
& $python -B scripts/research/m1_frontier_limits.py
& $python -B scripts/research/m1_frontier_protect.py select
& $python -B scripts/research/m1_frontier_protect.py score
& $python -B scripts/research/m1_frontier_protect.py markets
& $python -B scripts/research/m1_frontier_follow.py check
& $python -B scripts/research/m1_frontier_follow.py markets
& $python -B scripts/research/m1_frontier_follow.py windows
& $python -B scripts/research/m1_frontier_diagnose.py
& $python -B scripts/research/m1_frontier_view.py
& $python -B -m unittest discover -s scripts/research -p 'test_m1*.py'
```

## Verification

- All 340 research tests passed, including checks on buy and sell sizing, frozen quantities before fills, gap execution, trailing stops, daily resets and selection rules. These checks validate software behavior within the assumptions.
- Thirty candle controls and 745 earlier quote results matched. Scoring checked earlier decisions against truncated history. The first scenario set also checked 21-session trade prefixes against 42-session runs.
- The gap reconstruction verified the baseline ledger and holdings for every minute tested. Simulated shocks are independent revaluations. Exit entries and gap outcomes are in [trades](exits/trades.csv) and [gap checks](exits/gaps.csv).
- The 512 artificial markets have distinct price hashes across the [first](draws.csv) and [second](exits/draws.csv) sets. Model comparisons within a given set reuse the same prices. The two exit market tables both contain U01 as a control. Do not count its rows twice.
- Standard-cost candle and main quote ledgers include the modeled net cash flow. For each ticket, multiply the price difference by direction and remaining lots, subtract the fee for those lots, and add any partial proceeds after fees. Adverse slippage is already in the recorded fill prices.
- In the results, positive and profitable mean strictly above starting balance. Drawdown is measured from the running equity high, including open positions. A target touch counts the realized balance at a minute with no open position. The one- and two-month calendar starts are overlapping independent account resets. The earlier data uses 21 or 42 eligible sessions. A stress entry under candles doubles fee and slippage only. The scenario, calendar and combined tests also widen spread.
- The first round saves U04 in [selection](selection.csv). The second saves U01B in [exit selection](exits/selection.csv). The 6× comparisons and 0.50% pause follow-ups are exploratory. The generated tables and dashboard describe the fixed inputs in this study. If the archive or rules change, recheck the written findings separately.

[Return to study](REPORT.md)
