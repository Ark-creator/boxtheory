"""Paired tests on new resamples and all complete historical calendar starts."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
from m1_stability import BASE,panel,options,prepare,run,save,require,DAY,f
from m1_frontier import old, pace, prior
from m1_stability_history import older
from m1_climate_paths import summarize
import numpy as np
from m1_short_months import calendar,COUNTS

START_ID,COUNT = 192,32


def sample(task):
    rep,regime,codes = task
    src = sim.SOURCE
    draw = src.draw(rep)
    z = sim.prices(src,draw,rep,regime)
    bars = src.frames(z)
    m,data = prepare(pace.engine(bars,int((sim.DAYS[-1]+1)*DAY)))
    name = sim.REGIMES.index(regime)*COUNT + rep-START_ID+1
    if rep==START_ID:
        half,sub = prepare(pace.engine(bars,int(sim.DAYS[21]*DAY)))
        cutoff = int(sim.DAYS[21]*DAY)
        for code in {options(c)[0] for c in codes}:
            args,plans,info = data[code]
            require(sub[code][1]=={i:p for i,p in plans.items() if i<len(half)} and
                    sub[code][2]=={i:p for i,p in info.items() if i<cutoff} and
                    all(sub[code][0][k]=={i for i in args[k] if i<cutoff} for k in (2,3)),
                    "Earlier decision changed")
    rows = []
    for cost,opts in sim.COSTS.items():
        for code in codes:
            for n in sim.HORIZONS:
                end = int((sim.DAYS[n-1]+1)*DAY)
                row,book = run((m,data),code,sim.START,end,**opts)
                require(n==row["sessions"],"Session count")
                if n==21:
                    earlier = book.ledger
                    if rep==START_ID:
                        require(run((half,sub),code,sim.START,end,**opts)[0]==row,"Prefix replay changed")
                else:
                    require([t for t in book.ledger if t["opened"]<sim.DAYS[21]*DAY]==earlier,
                            "Prefix tickets changed")
                rows.append(dict(regime=regime,path=name,replicate=rep,cost=cost,**row))
    return rows,dict(path=name,regime=regime,replicate=rep,sha256=sim.fingerprint(m))


def scenarios(workers,codes):
    jobs = [(rep,k,codes) for rep in range(START_ID,START_ID+COUNT) for k in sim.REGIMES]
    rows,draws,summary = [],[],[]
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for j,(part,meta) in enumerate(pool.map(sample,jobs),1):
            rows.extend(part)
            draws.append(meta)
            if j%32==0:
                print("Markets completed",j,flush=True)
    existing = {t["sha256"] for d in (sim.DOC,prior.DOC,old.DOC,f.DOC,f.DOC/"exits") for t in pace.read("draws",d)}
    used = {t["sha256"] for t in draws}
    require(not existing & used and len(used)==len(jobs),"Duplicated path")
    for code in codes:
        for regime in ("All",*sim.REGIMES):
            for n in sim.HORIZONS:
                for cost in sim.COSTS:
                    g = [r for r in rows if (r["code"],r["sessions"],r["cost"])==(code,n,cost)
                         and (regime=="All" or r["regime"]==regime)]
                    require(len(g)==len({r["path"] for r in g})==
                            (len(jobs) if regime=="All" else COUNT),"Market coverage")
                    summary.append(dict(code=code,sessions=n,regime=regime,cost=cost,paths=len(g),**summarize(g)))
    save("scenarios",rows)
    save("draws",draws)
    save("scenarios-summary",summary)


def window_group(task):
    part,codes = task
    global CACHE
    if "CACHE" not in globals():
        CACHE = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    return [dict(test=name,start=first,end_exclusive=stop,**run(CACHE,c,a,z,**opts)[0])
            for n,first,stop,a,z in part for name,opts in
            ((("one",{}),) if n==1 else (("two",{}),("costs",sim.COSTS["stress"])))
            for c in codes]


def windows(workers,codes):
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    rows = []
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for part in pool.map(window_group,[(periods[i:i+6],codes) for i in range(0,len(periods),6)]):
            rows.extend(part)
    earlier = older()
    days = np.unique(earlier[0]["time"]//DAY).tolist()
    for d,z in zip(days,days[41:]):
        for c in codes:
            r,_ = run(earlier,c,d*DAY,(z+1)*DAY)
            require(r["sessions"]==42,"Older length")
            rows.append(dict(test="older",start=pace.stamp(d*DAY)[:10],
                             end_exclusive=pace.stamp((z+1)*DAY)[:10],**r))
    refs = {}
    for k in ("windows","calendar-stress","exits/windows"):
        for r in pace.read(k,f.DOC):
            if r.get("period")=="older" and r["months"]=="1":
                continue
            key = ("costs" if k=="calendar-stress" or r.get("cost")=="stress" else
                   "older" if r["period"]=="older" else "one" if r["months"]=="1" else "two")
            refs[r["code"],key,r["start"]] = r
    for t in rows:
        if t["code"] in BASE:
            ref = refs[t["code"],t["test"],t["start"]]
            require(all(float(ref[k])==t[k] for k in ("dd_pct","trades","net")),"Window drift")
    require(len(rows)==len(codes)*(COUNTS[1]+2*COUNTS[2]+39),"Window count")
    save("windows",rows)
    disjoint = []
    for c in codes:
        for test in ("two","costs"):
            after = ""
            for r in rows:
                if r["code"]==c and r["test"]==test and r["start"]>=after:
                    disjoint.append(r)
                    after = r["end_exclusive"]
    require(len(disjoint)==10*len(codes),"Disjoint count")
    save("disjoint",disjoint)
    print("Calendar and older accounts",len(rows),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=("windows","scenarios"))
    parser.add_argument("--workers",type=int,default=8)
    args = parser.parse_args()
    (scenarios if args.job=="scenarios" else windows)(args.workers,panel())
