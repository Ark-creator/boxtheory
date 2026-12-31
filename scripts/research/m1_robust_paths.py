"""Paired tests on new resamples and all complete historical calendar starts."""
from pathlib import Path
import sys
from statistics import median
from concurrent.futures import ProcessPoolExecutor
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
from m1_robust import focus, DOC, prepare,run,save,pace,require,DAY,prior
from m1_climate_paths import summarize
import m1_execution_2025 as past
import numpy as np
from m1_short_months import calendar,COUNTS

START_ID,COUNT = 96,32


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
        for code in codes:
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


def scenarios(workers,codes,prefix):
    jobs = [(rep,k,codes) for rep in range(START_ID,START_ID+COUNT) for k in sim.REGIMES]
    rows,draws,summary = [],[],[]
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for j,(part,meta) in enumerate(pool.map(sample,jobs),1):
            rows.extend(part)
            draws.append(meta)
            if j%32==0:
                print("Markets completed",j,flush=True)
    existing = {t["sha256"] for d in (sim.DOC,prior.DOC) for t in pace.read("draws",d)}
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
    save(prefix+"scenarios",rows)
    save(prefix+"draws",draws)
    save(prefix+"scenarios-summary",summary)


def window_group(part):
    part,codes = part
    global CACHE
    if "CACHE" not in globals():
        CACHE = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    m,data = CACHE
    rows = []
    for n,date,stop,a,z in part:
        for code in codes:
            r,_ = run(m,data,code,a,z)
            rows.append(dict(period="full",months=n,start=date,end_exclusive=stop,**r))
    return rows


def windows(workers,codes,prefix):
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    rows,summary = [],[]

    old = {(t["code"],int(t["months"]),t["start"]):t for name in ("windows","restored-windows")
           for t in pace.read(name,prior.DOC)}
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for part in pool.map(window_group,[(periods[i:i+8],codes) for i in range(0,len(periods),8)]):
            rows.extend(part)
    for r in rows:
        if r["code"] in ("S06","P12","W6"):
            ref = old[r["code"],r["months"],r["start"]]
            require(abs(float(ref["balance"])-r["balance"])<1e-6 and
                    abs(float(ref["dd_pct"])-r["dd_pct"])<1e-6 and
                    int(ref["trades"])==r["trades"],"Prior window mismatch")
    early = prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
    older_days = np.unique(early[0]["time"]//DAY).tolist()
    for n in (1,2):
        for d,z in zip(older_days,older_days[21*n-1:]):
            for code in codes:
                t,_ = run(*early,code,d*DAY,(z+1)*DAY)
                require(t["sessions"]==21*n,"Older session count")
                rows.append(dict(period="older",months=n,start=pace.stamp(d*DAY)[:10],
                                 end_exclusive=pace.stamp((z+1)*DAY)[:10],**t))
    for code in codes:
        for n,count in COUNTS.items():
            for period in ("older","full","late"):
                g = [r for r in rows if r["months"]==n and r["code"]==code and
                     (r["period"]==period or (period=="late" and r["start"]>="2026-07-01"))]
                expected = (81-n*21 if period=="older" else count if period=="full"
                            else sum(d>="2026-07-01" and h==n for h,d,*other in periods))
                require(len(g)==len({r["start"] for r in g})==expected,"Calendar count")
                summary.append(dict(code=code,months=n,period=period,windows=len(g),**summarize(g)))
    save(prefix+"windows",rows)
    save(prefix+"windows-summary",summary)
    print("Calendar and older accounts",len(rows),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=("windows","scenarios"))
    parser.add_argument("--workers",type=int,default=8)
    parser.add_argument("--follow",action="store_true",help="Separate post hoc high-return cases")
    args = parser.parse_args()
    codes = ("B02","B18") if args.follow else focus()
    (scenarios if args.job=="scenarios" else windows)(args.workers,codes,"additional-" if args.follow else "")
