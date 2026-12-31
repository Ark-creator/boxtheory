"""Paired tests on new resamples and all complete historical calendar starts."""
from pathlib import Path
import sys
from statistics import median
from concurrent.futures import ProcessPoolExecutor
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
from m1_climate import FOCUS, DOC, prepare,run,save,pace,require,DAY
import numpy as np
from m1_short_months import calendar,COUNTS

START_ID,COUNT = 64,32


def summarize(g):
    end = [r["balance"] for r in g]
    return dict(profitable=sum(v>1000 for v in end),flat=end.count(1000),median=round(median(end),6),
                best=max(end),worst=min(end),max_dd=max(t["dd_pct"] for t in g),
                peak_closed=max(t["peak_closed"] for t in g),peak_flat=max(t["peak_flat"] for t in g),
                touched=sum(bool(t["first_hit_day"]) for t in g),finished=sum(v>=4000 for v in end),
                median_trades=median(t["trades"] for t in g))


def sample(task):
    rep,regime = task
    src = sim.SOURCE
    draw = src.draw(rep)
    z = sim.prices(src,draw,rep,regime)
    bars = src.frames(z)
    m,data = prepare(pace.engine(bars,int((sim.DAYS[-1]+1)*DAY)))
    name = sim.REGIMES.index(regime)*COUNT + rep-START_ID+1
    if rep==START_ID:
        half,sub = prepare(pace.engine(bars,int(sim.DAYS[21]*DAY)))
        cutoff = int(sim.DAYS[21]*DAY)
        for code in FOCUS:
            args,plans,info = data[code]
            require(sub[code][1]=={i:p for i,p in plans.items() if i<len(half)} and
                    sub[code][2]=={i:p for i,p in info.items() if i<cutoff} and
                    all(sub[code][0][k]=={i for i in args[k] if i<cutoff} for k in (2,3)),
                    "Earlier decision changed")
    rows = []
    for cost,opts in sim.COSTS.items():
        for code in FOCUS:
            for n in sim.HORIZONS:
                end = int((sim.DAYS[n-1]+1)*DAY)
                row,book = run(m,data,code,sim.START,end,**opts)
                require(n==row["sessions"],"Session count")
                if n==21:
                    earlier = book.ledger
                    if rep==START_ID:
                        require(run(half,sub,code,sim.START,end,**opts)[0]==row,"Prefix replay changed")
                else:
                    require([t for t in book.ledger if t["opened"]<sim.DAYS[21]*DAY]==earlier,
                            "Prefix tickets changed")
                rows.append(dict(regime=regime,path=name,replicate=rep,cost=cost,**row))
    return rows,dict(path=name,regime=regime,replicate=rep,sha256=sim.fingerprint(m))


def scenarios(workers):
    jobs = [(rep,k) for rep in range(START_ID,START_ID+COUNT) for k in sim.REGIMES]
    rows,draws,summary = [],[],[]
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for j,(part,meta) in enumerate(pool.map(sample,jobs),1):
            rows.extend(part)
            draws.append(meta)
            if j%32==0:
                print("Markets completed",j,flush=True)
    existing = {t["sha256"] for t in pace.read("draws",sim.DOC)}
    used = {t["sha256"] for t in draws}
    require(not existing & used and len(used)==len(jobs),"Duplicated path")
    for code in FOCUS:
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


def window_group(part):
    global CACHE
    if "CACHE" not in globals():
        CACHE = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    m,data = CACHE
    rows = []
    for n,date,stop,a,z in part:
        for code in FOCUS:
            r,_ = run(m,data,code,a,z)
            rows.append(dict(months=n,start=date,end_exclusive=stop,**r))
    return rows


def windows(workers):
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    rows,summary = [],[]
    old = {(r["code"],int(r["months"]),r["start"]):r for r in pace.read("month-windows",pace.DOC)}
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for part in pool.map(window_group,[periods[i:i+8] for i in range(0,len(periods),8)]):
            rows.extend(part)
    for r in rows:
        if r["code"] in ("S06","P12"):
            ref = old[r["code"],r["months"],r["start"]]
            require(abs(float(ref["end_usd"])-r["balance"])<1e-6 and
                    abs(float(ref["dd_pct"])-r["dd_pct"])<1e-6 and
                    int(ref["trades"])==r["trades"],"Previous month mismatch")
    for code in FOCUS:
        for n,count in COUNTS.items():
            g = [r for r in rows if r["code"]==code and r["months"]==n]
            require(len(g)==len({r["start"] for r in g})==count,"Calendar count")
            summary.append(dict(code=code,months=n,windows=count,**summarize(g)))
    save("windows",rows)
    save("windows-summary",summary)
    print("Calendar accounts",len(rows),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=("windows","scenarios"))
    parser.add_argument("--workers",type=int,default=8)
    args = parser.parse_args()
    (scenarios if args.job=="scenarios" else windows)(args.workers)
