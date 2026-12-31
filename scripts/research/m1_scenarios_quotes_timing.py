"""Post hoc dispatch timing sensitivity for the same 24 paired quote paths."""
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_scenarios_quotes import (DOC, CASES, DAY, FINAL, SESSIONS, START, source,
    build, draws, signals, replay, save, require)
from m1_lab import read

TIMINGS = ((50,0),(150,150),(300,0))


def main():
    m, quotes, days = source()
    rows, summary = [], []
    for name, picks in draws(days):
        candles, clock = build(m, quotes, days, picks, SESSIONS, FINAL)
        stop = SESSIONS[-1]+DAY
        full, data = signals(candles, stop)
        for pre,extra in TIMINGS:
            for code,policy in CASES:
                row = replay(name,full,data,clock,START,stop,code,policy,1,pre=pre,extra=extra)
                rows.append(dict(check_ms=pre, recheck_ms=extra, **row))
        del clock
        print(name,len(rows),flush=True)
    main_runs = {(r["path"],r["code"],r["policy"]):float(r["end_usd"])
                 for r in read("paths",DOC) if r["sessions"]=="42" and r["cost"]=="1"}
    for pre,extra in TIMINGS:
        for code,policy in CASES:
            group = [r for r in rows if (r["check_ms"],r["recheck_ms"],r["code"],r["policy"])
                     ==(pre,extra,code,policy)]
            require(len(group)==24 and all(t["sessions"]==42 for t in group),"Timing count")
            ends = [r["end_usd"] for r in group]
            delta = [t["end_usd"]-main_runs[t["path"],code,policy] for t in group]
            summary.append(dict(check_ms=pre,recheck_ms=extra,code=code,policy=policy,
                positive=sum(v>1000 for v in ends),paths=len(ends),worst=min(ends),best=max(ends),
                median=round(median(ends),6), median_change=round(median(delta),6),
                worst_dd=max(r["max_dd_pct"] for r in group),
                touched_4x=sum(r["touched_4x"] for r in group),
                finished_4x=sum(r["finished_4x"] for r in group)))
            print(summary[-1])
    save("timing", rows, DOC)
    save("timing-summary", summary, DOC)


if __name__=="__main__":
    main()
