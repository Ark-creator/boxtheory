"""Independent 2025, 2026, spread, gap and restart replays for the extra order checks."""
from pathlib import Path
from statistics import median
from concurrent.futures import ProcessPoolExecutor
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04select_history import (sim, full, periods, EXT_START, JULY, EXT_END,
                                   DAY, stamp, np, CHECKS, fills)
from m1_u04select_guard import primary, Book, BENCH, DOC, panel, save, run, require
from m1_ueadaptive_gaps import gap, summarize


class Observed(gap.Observe,Book):
    pass


def reference(file,fields):
    return {tuple(r[k] for k in fields):r for r in primary.read(file) if r["model"] in BENCH}


def verify(refs,key,r):
    if r["model"] in BENCH:
        source = refs.pop(key)
        require(all(abs(float(source[k])-r[k])<.000001 for k in CHECKS),"Changed reference")


def diagnostics():
    sim.init()
    ref = reference("history",("model","phase","cost"))
    previous = {}
    rows,trades,stress = [],[],[]
    for phase,data,a,z in periods():
        for cost,opts in sim.COSTS.items():
            for code in panel():
                observe = cost==phase=="base"
                r,b = run(*data,code,a,z,book_type=Observed if observe else Book,**opts)
                verify(ref,(r["model"],phase,cost),r)
                require(r["sessions"]==dict(older=80,early=106,late=125,base=231)[phase],"Missing dates")
                if phase=="early":
                    previous[code,cost]=b.ledger
                if phase=="base":
                    require(previous[code,cost]==[t for t in b.ledger if t["opened"]<JULY],"Changed prefix")
                if observe:
                    gap.verify(b.ledger,b.snapshots,b.exit_index)
                    for q in gap.BPS:
                        result,_,_ = summarize(code,q,b.snapshots.values(),len(b.ledger))
                        stress.append(result)
                rows.append(dict(phase=phase,cost=cost,**r))
                trades.extend(fills(code,b,cost,phase))
    require(not ref,"Missing reference replays")
    save("history",rows)
    save("trades",trades)
    save("gaps",stress)
    print("Verified histories, gaps and early decisions",flush=True)


def variants(code):
    sim.init()
    data = full()
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY) if JULY<=d*DAY<EXT_END]
    spreads,windows = [],[]
    for cost,opts in sim.COSTS.items():
        for phase,a in (("base",EXT_START),("late",JULY)):
            for shift in range(-2,3):
                width = round(opts["spread"]+shift/100,2)
                r,_ = run(*data,code,a,EXT_END,**dict(opts,spread=width))
                spreads.append(dict(cost=cost,phase=phase,change_cents=shift,spread=width,**r))
        for i,(a,last) in enumerate(zip(days,days[41:])):
            r,b = run(*data,code,a,last+DAY,**opts)
            one = round(sum(t["usd"] for t in b.ledger if t["closed"]<days[i+21]),6)
            require(r["sessions"]==42,"Window length")
            windows.append(dict(cost=cost,start=stamp(a)[:10],last=stamp(last)[:10],
                                first_net=one,second_net=round(r["net"]-one,6),**r))
    return spreads,windows


def sensitivity():
    with ProcessPoolExecutor(2) as pool:
        data = list(pool.map(variants,panel()))
    for idx,file,fields in [(0,"spread",("model","phase","cost","change_cents")),
                            (1,"windows",("model","start","cost"))]:
        rows = [r for pair in data for r in pair[idx]]
        ref = reference(file,fields)
        for r in rows:
            verify(ref,tuple(str(r[k]) for k in fields),r)
        require(not ref and len(rows)==(80,672)[idx],"Incomplete sensitivity test")
        save(file,rows)
    out = []
    for code in panel():
        a,b = [[t for t in rows if t["code"]==code and t["cost"]==cost] for cost in ("base","stress")]
        require(len(a)==len(b)==84 and all(x["start"]==y["start"] for x,y in zip(a,b)),"Unpaired dates")
        out.append(dict(model=a[0]["model"],runs=len(a),positive=sum(t["net"]>0 for t in a),
                 high_positive=sum(t["net"]>0 for t in b),
                 both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                 halves_both_costs=sum(min(t[k] for t in pair for k in ("first_net","second_net"))>0
                                       for pair in zip(a,b)),
                 median=round(median(t["net"] for t in a),6), high_median=round(median(t["net"] for t in b),6),
                 worst_dd=max(t["dd_pct"] for t in a+b), max_flat=max(t["peak_flat"] for t in a+b)))
    save("window-summary",out)
    print("Verified restarts and spreads",flush=True)


if __name__=="__main__":
    DOC.mkdir(exist_ok=True)
    diagnostics()
    sensitivity()
