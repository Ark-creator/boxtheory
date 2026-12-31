# Reproduction and quality checks

Extract the archive and open `index.html` to use the offline comparison. Keep the report folders alongside it. The ZIP contains the analysis, dashboard and results. Rerunning uses the Python files in the existing project workspace, its private local MT5 archives and previous benchmark results. Raw broker archives are excluded from the ZIP. No terminal account access is needed.

Use PowerShell from the project root. These commands regenerate the result tables and dashboard. The written reports describe the fixed inputs and should be reviewed if data or assumptions change.

```powershell
$python = "mt5_bridge/.venv/Scripts/python.exe"
& $python -B scripts/research/m1_stability_history.py select
& $python -B scripts/research/m1_stability_history.py score
& $python -B scripts/research/m1_stability_quotes.py
& $python -B scripts/research/m1_stability_paths.py windows --workers 8
& $python -B scripts/research/m1_stability_paths.py scenarios --workers 10
& $python -B scripts/research/m1_stability_summary.py
& $python -B scripts/research/m1_stability_data.py
& $python -B scripts/research/m1_stability_bridge.py
& $python -B scripts/research/m1_stability_range.py
& $python -B scripts/research/m1_stability_pause.py score
& $python -B scripts/research/m1_stability_pause.py windows
& $python -B scripts/research/m1_stability_pause.py markets
& $python -B scripts/research/m1_stability_pause.py summary
& $python -B scripts/research/m1_stability_check.py recheck
& $python -B scripts/research/m1_stability_check.py timing
& $python -B scripts/research/m1_stability_check.py gaps
& $python -B scripts/research/m1_stability_blocks.py
& $python -B scripts/research/m1_stability_blocks.py --follow
& $python -B scripts/research/m1_stability_view.py
& $python -B -m unittest discover -s scripts/research -p 'test_m1*.py'
```

## Recorded checks

- 358 research tests passed, including checks on the 6× cap, cost filters, long and short sizing, entry timing, daily pauses and strict paired comparisons.
- The primary study used 29 strategies in 348 development runs, 145 candle comparisons and 174 fixed quote replays. It checked 557 previous timing controls. The selected pair, original benchmarks and exploratory K06 produced 5,016 historical resets, 8,192 synthetic account results and 1,144 quote sensitivity results.
- The first 256 price paths use IDs 192–223. The pause follow-up uses 224–255 and additionally replays the first batch on identical prices. Each set pairs the same 32 source draws across eight environments. Both use five-session blocks sampled from the same 2026 history. All 512 price hashes were distinct.
- The raw quote checks verified bid prices, minute boundaries, count of bid changes and closing-time alignment of the indicators. Holding the decision prices fixed, delayed requests cannot change lots after submission. Quote schedules use 50–300 ms check and 100–500 ms transmission delays. The extra case adds 150 ms to one allowed price refresh. The timing schedules are independent of the signals. Prices are shared.
- A profitable account ends above $1,000. A joint improvement requires strictly more net and smaller maximum equity drawdown in the same test. A target hit requires at least $4,000 in realized balance with no position open at the end of a minute. The dashboard and primary summary report net profit in dollars. The separate scenario summaries and quote block tables report ending balances. The account size must be subtracted to obtain net.
- The two main changes were chosen in the [development screen](selection.csv). K06, the range filters, the earlier pause, and the December 23 checks are exploratory. The [original plan](PLAN.md) and [pause plan](pause/PLAN.md) specify which inputs informed each comparison.

[Study report](REPORT.md)
