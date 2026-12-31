"""Size each calendar window independently. Validate selected windows from the original M1 bars."""
import csv
import sys
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_calendar import calendar_windows
from m1_target import CASES, DAY, DOC, EXT_END, EXT_START, engine, label, load_extension, run, signals, write


def summarize(m, plans, scenario, spread):
    times = m["time"]
    days = np.unique(times[(times >= EXT_START) & (times < EXT_END)]//DAY).tolist()
    with (DOC/"comparison.csv").open(encoding="utf8") as f:
        history = {row["test"]:row for row in csv.DictReader(f) if row["scenario"] == scenario}
    details, summary, audits = [], [], []
    for case in CASES:
        selected = plans[-1 if case.mode == "drawdown" else case.mask & 7]
        result, book = run(case, m, selected, EXT_START, EXT_END, spread=spread)
        if (result["volume_skips"] or result["margin_skips"] or result["days"] != len(days)
                or result["net_usd"] != float(history[case.name]["net_usd"])):
            raise ValueError("Calendar controls changed")
        check_windows(case, m, selected, days, book, scenario, spread, details, summary, audits)
    return details, summary, audits


def check_windows(case, m, selected, days, book, scenario, spread, details, summary, audits, **options):
    rows = calendar_windows(book.ledger, days, EXT_END//DAY, spread=spread)
    details.extend(dict(test=case.name, **r) for r in rows)
    for n in (1, 2):
        sample = sorted((r for r in rows if r["months"] == n), key=lambda r:r["end_usd"])
        if len(sample) != (210 if n == 1 else 189):
            raise ValueError("Incomplete history")
        values = [r["end_usd"] for r in sample]
        middle = len(sample)//2
        for pos in sorted({0, (len(sample)-1)//2, middle, len(sample)-1}):
            item = sample[pos]
            fresh, _ = run(case, m, selected, label(item["start"]), label(item["end_exclusive"]), spread=spread, **options)
            if (abs(fresh["balance"]-item["end_usd"]) > 1e-5
                    or abs(fresh["peak_balance"]-item["peak_closed_usd"]) > 1e-5
                    or fresh["closed"] != item["trades"]):
                raise ValueError((case.name, item, fresh))
            audits.append(dict(test=case.name, **item, full_replay_end=fresh["balance"],
                               full_replay_peak=fresh["peak_balance"],
                               drawdown_pct=fresh["equity_drawdown_pct"]))
        summary.append(dict(test=case.name, months=n, windows=len(sample),
                   doubled=sum(r["doubled"] for r in sample), losing=sum(v < 1000 for v in values),
                   median_end=round(median(values), 6), worst_end=values[0], best_end=values[-1],
                   best_start=sample[-1]["start"], best_end_exclusive=sample[-1]["end_exclusive"],
                   max_closed=max(r["peak_closed_usd"] for r in sample),
                   upper_bound=max(r["target_bound_usd"] for r in sample)))
        print(scenario, case.name, n, *[summary[-1][k] for k in ("doubled","losing","median_end","worst_end",
              "best_end","max_closed")], flush=True)


def main():
    e = engine(load_extension()[0], EXT_END)
    plans = signals(e)
    costs, verifications = [], []
    for name, spread in (("base", .22), ("cheaper", .16), ("wide", .32)):
        details, summary, audits = summarize(e.f.m, plans, name, spread)
        if name == "base":
            write("windows.csv", details)
            write("window-summary.csv", summary)
        costs.extend(dict(spread=spread, **r) for r in summary)
        verifications.extend(dict(spread=spread, **r) for r in audits)
    write("window-spreads.csv", costs)
    write("window-audit.csv", verifications)


if __name__ == "__main__":
    main()
