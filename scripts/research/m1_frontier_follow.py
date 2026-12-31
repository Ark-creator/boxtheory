"""Post hoc review of the half-percent pauses and original second-round choice."""
from concurrent.futures import ProcessPoolExecutor
import argparse
from statistics import median
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_frontier_protect import (DAY, DOC, DEST, EXT_END, sim, q, run, replay, engine,
    prepare, save, pace, focus, markets, timing, summarize, require, options, Protected)
from m1_frontier_paths import calendar, past, np
from m1_frontier_gap import inspect, summarize as gap_summary

EXTRA = ("U01","U01A","T01","T01A")
MODELS = (*EXTRA,"U01B")


def history(chunk):
    global cache
    if "cache" not in globals():
        cache = prepare(engine(sim.SOURCE.bars,EXT_END))
    return [dict(period="full",months=n,start=day,end_exclusive=stop,cost=cost,
                 **replay(cache,c,a,z,**opts)) for n,day,stop,a,z in chunk
            for c in MODELS for cost,opts in sim.COSTS.items() if n==2 or cost=="base"]


def windows():
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    with ProcessPoolExecutor(max_workers=8,initializer=sim.init) as pool:
        rows = [r for part in pool.map(history,[periods[i:i+5] for i in range(0,len(periods),5)]) for r in part]
    older = prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
    dates = np.unique(older[0]["time"]//DAY).tolist()
    for n in (1,2):
        for a,z in zip(dates,dates[21*n-1:]):
            for code in MODELS:
                r = replay(older,code,a*DAY,(z+1)*DAY)
                rows.append(dict(period="older",months=n,start=pace.stamp(a*DAY)[:10],
                            end_exclusive=pace.stamp((z+1)*DAY)[:10],cost="base",**r))
    require(len(rows)==len(MODELS)*(210+189*2+39+60),"Missing starts")
    refs = {(t["code"],t["start"],t.get("months","2"),k):t for name,k in
            (("windows","base"),("calendar-stress","stress")) for t in pace.read(name,DOC)}
    lookup = {(t["code"],t["start"],t["months"],t["cost"]):t for t in rows}
    require(len(lookup)==len(rows),"Duplicate window")
    for (code,day,n,cost),t in lookup.items():
        if code in ("T01","U01"):
            ref = refs[code,day,str(n),cost]
            require(all(float(ref[k])==t[k] for k in ("net","trades","dd_pct")),"Historical drift")
    summary = []
    for cost in sim.COSTS:
        for flag in ("older","full"):
            for n in (1,2):
                for c in MODELS:
                    g = [x for x in rows if (x["cost"],x["period"],x["months"],x["code"])==(cost,flag,n,c)]
                    if g:
                        pairs = [(r,lookup[c[:3],r["start"],n,cost]) for r in g]
                        summary.append(dict(code=c,period=flag,months=n,cost=cost,windows=len(g),
                            joint=sum(x["net"]>y["net"] and x["dd_pct"]<y["dd_pct"] for x,y in pairs),
                            median_delta=round(median(x["net"]-y["net"] for x,y in pairs),6),**summarize(g)))
    save("windows",rows)
    save("windows-summary",summary)
    print("Exit starts",len(rows),flush=True)


def check():
    m,quotes,days = q.source()
    candles,clock = q.build(m,quotes,days,range(len(days)),days,q.TICK_START)
    ctx = (*prepare(engine(candles,q.FINAL)),clock,days)
    more = timing(ctx,EXTRA[:2])+timing(ctx,EXTRA[2:])
    save("additional-delay",more)
    combined = more + [r for r in pace.read("delay",DEST) if r["code"]==focus()[1]]
    groups = {(r["code"],int(r["sample"])):r for r in combined}
    require(len(groups)==len(combined)==len(MODELS)*64,"Delay count")
    stats = []
    for c in MODELS:
        pairs = [(groups[c,i],groups[c[:3],i]) for i in range(1,65)]
        net = [float(r["net"]) for r,t in pairs]
        stats.append(dict(code=c,positive=sum(v>0 for v in net),median=round(median(net),6),
                          worst=min(net),best=max(net),max_dd=max(float(x["dd_pct"]) for x,y in pairs),
                          joint=sum(float(x["net"])>float(y["net"]) and float(x["dd_pct"])<float(y["dd_pct"])
                                    for x,y in pairs)))
    save("timing-summary",stats)
    m,data = prepare(engine(sim.Source().bars,EXT_END))
    results,ledger = [],[]
    for code in MODELS:
        class ExitBook(Protected):
            def __init__(self,c,*args,**opts):
                super().__init__(c,*args,rule=code[3:],**opts)
        def checked(*args):
            baseline,b = run(*args,book_type=ExitBook)
            ledger.extend(dict(code=code,**dict(t,opened=pace.stamp(t["opened"]),closed=pace.stamp(t["closed"])))
                          for t in b.ledger)
            return baseline,b
        views,count = inspect(m,data,checked,code[:3])
        results.extend(gap_summary(code,bps,views,count)[0] for bps in (50,100,200))
    save("gaps",results)
    save("trades",ledger)
    print("Exit gap and timing analysis",len(ledger),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = {"windows":windows,"check":check,"markets":lambda:markets(EXTRA,"additional-")}
    parser.add_argument("job",choices=tasks)
    tasks[parser.parse_args().job]()
