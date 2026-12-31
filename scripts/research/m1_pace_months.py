"""Fresh one- and two-month MT5 candle replays for S06 and its streak variants."""
import sys
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_calendar import INITIAL, TARGET
from m1_exposure import flat_target, load_extension
from m1_pace import DAY, EXT_END, engine, prepare, read, replay, require, save, stamp
from m1_short_months import COUNTS, DOC as PRIOR, calendar

CODES = ("S06", "P11", "P12")


def window(m, data, code, period):
    n, first, stop, start, until = period
    # A separate book resets the loss streak, pause and capital for each window.
    r, b = replay(m, data, code, start, until)
    require(b.initial == INITIAL and b.leverage == 500 and not b.active, "Account mismatch")
    balance, crossed = b.initial, ""
    for ticket in b.ledger:
        balance += ticket["usd"]
        if balance >= TARGET and not crossed:
            crossed = stamp(ticket["closed"])
    require(abs(balance - b.balance) < 1e-6 and bool(crossed) == (b.closed_peak >= TARGET),
            "Closed balance or target mismatch")
    when, amount = flat_target(b) if crossed else ("", None)
    require(balance < TARGET or when, "Ending target without a flat settlement")
    return dict(code=code, months=n, start=first, end_exclusive=stop, sessions=r["days"],
                trades=r["closed"], end_usd=r["balance"], peak_closed_usd=round(b.closed_peak, 6),
                dd_pct=r["equity_drawdown_pct"], finished_double=balance >= TARGET,
                touched_double=bool(crossed), first_double=crossed, flat_double=bool(when),
                flat_time=when, flat_usd=amount)


def summarize(code, n, group, reference):
    require(len(group) == len(reference) == COUNTS[n], "Window count mismatch")
    values = [r["end_usd"] for r in group]
    deltas = [round(v - ref["end_usd"], 6) for v, ref in zip(values, reference)]
    return dict(code=code, months=n, windows=len(values),
                profitable=sum(v > INITIAL for v in values), flat=values.count(INITIAL),
                losing=sum(v < INITIAL for v in values), worst=min(values),
                median=round(median(values), 6), best=max(values),
                touched_double=sum(r["touched_double"] for r in group),
                flat_double=sum(r["flat_double"] for r in group),
                finished_double=sum(r["finished_double"] for r in group),
                worst_dd_pct=max(r["dd_pct"] for r in group),
                ahead_of_s06=sum(d > 0 for d in deltas), tied_s06=deltas.count(0),
                median_delta_vs_s06=round(median(deltas), 6))


def disjoint(records):
    """First eligible start on or after the preceding exclusive endpoint."""
    out = []
    for code in CODES:
        for months in COUNTS:
            earliest = ""
            for t in records:
                if t["code"]==code and int(t["months"])==months and t["start"]>=earliest:
                    out.append(t)
                    earliest = t["end_exclusive"]
    save("month-disjoint",out)


def main():
    study = engine(load_extension()[0], EXT_END)
    m, data = study.f.m, prepare(study)
    days = np.unique(m["time"] // DAY).tolist()
    require(len(days) == 231, "Unexpected session count")
    periods = calendar(days, "L21")
    previous = [r for r in read("month-windows", PRIOR) if r["code"] == "S06"]
    require(len(periods) == len(previous) == sum(COUNTS.values()), "Incomplete S06 benchmark")
    records, stats, reference = [], [], {}
    for code in CODES:
        rows = [window(m, data, code, p) for p in periods]
        if code == "S06":
            for row, old in zip(rows, previous):
                require({k: "" if v is None else str(v) for k, v in row.items()} == old,
                        f"Prior S06 mismatch at {row['start']} for {row['months']} months")
        for n in COUNTS:
            group = [r for r in rows if r["months"] == n]
            if code == "S06":
                reference[n] = group
            stats.append(summarize(code, n, group, reference[n]))
            print(stats[-1], flush=True)
        records.extend(rows)
    save("month-windows", records)
    save("month-summary", stats)
    disjoint(records)


if __name__ == "__main__":
    main()
