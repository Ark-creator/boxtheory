"""Additional cost stress, nonoverlapping outcomes and trade concentration."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_robust import run,prepare,focus,save,pace,require,prior,DAY,DOC
from m1_robust_paths import sim,summarize,calendar,past,np


def panel():
    return (*focus(),"B02","B18")


def costs(part):
    global bars
    if "bars" not in globals():
        bars = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    return [dict(start=first,end_exclusive=stop,**run(*bars,c,a,z,spread=.32,cost=2)[0])
            for n,first,stop,a,z in part for c in panel()]


def concentration(m,d,a,z,phase):
    cases = []
    for c in panel():
        full,b = run(m,d,c,a,z)
        by_day = Counter()
        for t in b.ledger:
            by_day[t["opened"]//DAY] += t["usd"]
        dates = [day for day,pnl in by_day.most_common(3)]
        omit,_ = run(m,d,c,a,z,omit=dates)
        cases.append(dict(code=c,phase=phase,base=full["net"],trades=len(b.ledger),
                          excluded=" ".join(pace.stamp(t*DAY)[:10] for t in dates),
                          best_three=round(sum(by_day[t] for t in dates),6),
                          omission_net=omit["net"],omission_dd=omit["dd_pct"],
                          pullbacks=full["pullbacks"],
                          pullback_net=round(sum(t["usd"] for t in b.ledger if t["kind"]=="pullback"),6)))
    return cases


def main():
    src = sim.Source()
    ps = [p for p in calendar(np.unique(src.bars["M1"]["time"]//DAY).tolist(),"L21") if p[0]==2]
    with ProcessPoolExecutor(max_workers=10,initializer=sim.init) as pool:
        rows = [t for g in pool.map(costs,[ps[i:i+6] for i in range(0,len(ps),6)]) for t in g]
    old = {(r["code"],r["first"]):r for r in pace.read("verification",prior.DOC)
           if r["test"]=="higher_cost_2026"}
    for t in rows:
        if t["code"] in ("W6","S06","P12"):
            prev = old[t["code"],t["start"]]
            require(abs(t["balance"]-float(prev["balance"]))<1e-5 and
                    abs(t["dd_pct"]-float(prev["dd_pct"]))<1e-5,"Cost replay mismatch")
    windows = pace.read("windows",DOC)+pace.read("additional-windows",DOC)
    disjoint,comparison = [],[]
    for c in panel():
        group = [r for r in rows if r["code"]==c]
        dates = ""
        matched = []
        for t in windows:
            if t["months"]!="2" or t["period"]!="full" or t["code"]!=c:
                continue
            ref = next(x for x in windows if x["code"]=="W6" and x["start"]==t["start"] and x["months"]=="2")
            matched.append(round(float(t["balance"])-float(ref["balance"]),6))
            if t["start"]>=dates:
                disjoint.append(t)
                dates = t["end_exclusive"]
        require(len(matched)==len(group)==189,"Calendar starts")
        comparison.append(dict(code=c,base_ahead_w6=sum(x>0 for x in matched),
                       base_tied_w6=matched.count(0),base_median_difference_w6=round(median(matched),6),
                       stress_windows=len(group),**summarize(group)))
    require(len(disjoint)==5*len(panel()),"Independent starts")
    save("disjoint",disjoint)
    save("calendar-stress",rows)
    save("calendar-check",comparison)
    print("Cost windows",len(rows),flush=True)
    older = prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
    full = prepare(pace.engine(src.bars,pace.EXT_END))
    save("concentration",concentration(*older,past.START,past.END,"older")+
                          concentration(*full,pace.EXT_START,pace.EXT_END,"base"))


if __name__=="__main__":
    main()
