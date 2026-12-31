"""Sensitivity of the fixed midday exclusion to historical starts and spreads."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_levelentry import read, require, run, stamp, DAY
from m1_levelentry_history import full, sim, JULY, EXT_START, EXT_END, np
from m1_levelentry_hours import MODELS, restrict, save


def assess(name):
    sim.init()
    data = restrict(full(),"12-15")
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY) if JULY<=d*DAY<EXT_END]
    spread, windows = [],[]
    reference = {(r["phase"],r["cost"]):r for r in read("hours/history")
                 if r["model"]==name and r["skip"]=="12-15"}
    base = {(r["phase"],r["cost"],int(r["change_cents"])):r for r in read("spread") if r["model"]==name}
    for cost,opts in sim.COSTS.items():
        for phase,start in (("base",EXT_START),("late",JULY)):
            for shift in range(-2,3):
                width = round(opts["spread"]+shift/100,2)
                r,b = run(*data,name+"-P35",start,EXT_END,**dict(opts,spread=width))
                if not shift:
                    require(all(abs(r[k]-float(reference[phase,cost][k]))<1.e-6
                                for k in ("net","trades","dd_pct")),"Center mismatch")
                ref = base[phase,cost,shift]
                spread.append(dict(phase=phase,cost=cost,change_cents=shift,spread=width,
                                   parent_net=ref["net"],parent_dd=ref["dd_pct"],**r))
        for i,(left,right) in enumerate(zip(days,days[41:])):
            r,b = run(*data,name+"-P35",left,right+DAY,**opts)
            require(r["sessions"]==42 and all(t["session"]!="12-15" for t in b.ledger),"Invalid window")
            one = sum(t["usd"] for t in b.ledger if t["closed"]<days[i+21])
            windows.append(dict(start=stamp(left)[:10],last=stamp(right)[:10],cost=cost,
                                first_net=round(one,6),second_net=round(r["net"]-one,6),**r))
    return spread,windows


if __name__=="__main__":
    with ProcessPoolExecutor(2) as pool:
        parts = list(pool.map(assess, MODELS))
    spreads = [r for s,_ in parts for r in s]
    rows = [r for _,w in parts for r in w]
    require(len(spreads)==40 and len(rows)==336,"Missing sensitivity cases")
    save("midday-spread",spreads)
    save("midday-windows",rows)
    summary = []
    for name in MODELS:
        a,b = [[r for r in rows if r["model"]==name and r["cost"]==cost] for cost in ("base","stress")]
        require(len(a)==len(b)==84 and all(x["start"]==y["start"] for x,y in zip(a,b)),"Pairing")
        summary.append(dict(model=name, windows=len(a),
            both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
            halves_both_costs=sum(min(t[k] for t in pair for k in ("first_net","second_net"))>0
                                  for pair in zip(a,b)),
            median=round(median(t["net"] for t in a),6),high_median=round(median(t["net"] for t in b),6),
            worst_dd=max(t["dd_pct"] for t in a+b),max_flat=max(t["peak_flat"] for t in a+b)))
    save("midday-summary",summary)
    print(summary)
