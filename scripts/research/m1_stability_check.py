"""Check the pause rule on previously seen prices and without December 23 entries."""
from concurrent.futures import ProcessPoolExecutor
from statistics import median,mean
from pathlib import Path
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_stability_pause as p
from m1_stability import f,stamp,DAY,require,read
from m1_stability_quotes import q,tape
from m1_frontier_gap import inspect,summarize
from m1_stability_pause import save,CASES,sim,pace,DOC,run


def recheck():
    jobs = [(i,k) for i in range(192,224) for k in sim.REGIMES]
    by = {(int(t["replicate"]),t["regime"]):t["sha256"] for t in read("draws")}
    prior = {(int(t["replicate"]),t["regime"],t["code"],t["cost"]):t
             for t in read("scenarios") if t["sessions"]=="42" and t["code"] in CASES}
    out = []
    with ProcessPoolExecutor(max_workers=9,initializer=sim.init) as pool:
        for rows,x in pool.map(p.sample,jobs):
            key = x["replicate"],x["regime"]
            require(x["sha256"]==by.pop(key),"Different market")
            for r in rows:
                if r["code"] in CASES[:2]:
                    ref = prior.pop((*key,r["code"],"base" if r["test"]=="sim42" else "stress"))
                    require(all(r[k]==float(ref[k]) for k in ("net","dd_pct","trades")),"Parent drift")
                out.append(r)
    require(not by and not prior,"Missing market")
    save("previous",out)
    other = pace.read("scenarios",DOC)
    rows = []
    for source,items in (("previous",out),("new",other),("both",out+other)):
        for c in CASES:
            for test in ("sim42","harsh42"):
                for regime in ("All",*sim.REGIMES):
                    g = [r for r in items if r["code"]==c and r["test"]==test and
                         (regime=="All" or r["regime"]==regime)]
                    net = [float(r["net"]) for r in g]
                    rows.append(dict(source=source,code=c,test=test,regime=regime,runs=len(net),
                         profitable=sum(x>0 for x in net),flat=net.count(0.),mean=round(mean(net),6),
                         median=round(median(net),6),worst=min(net),best=max(net),
                         max_dd=max(float(r["dd_pct"]) for r in g),
                         touched=sum(int(r["first_hit_day"])>0 for r in g),finished=sum(x>=3000 for x in net)))
    save("repeat",rows)
    print("Historical scenario repeat",len(out))


def timing():
    data,clock,days = tape()
    labels = {int(t):stamp(t) for t in data[0]["time"]}
    omitted, = [d//DAY for d in days if stamp(d)[:10]=="2026-12-23"]
    originals = {(r["code"],r["test"],int(r["sample"])):r for r in pace.read("timing",DOC)
                 if r["test"]!="omit"}
    results = []
    for draw,pairs in q.prior.schedules(data[0]["time"]):
        schedule = q.prior.Schedule(pairs,labels)
        for name,extra in (("jitter",0),("extra",150)):
            for c in CASES:
                r,b = run(data,c,q.TICK_START,q.FINAL,clock=clock,schedule=schedule,
                          omit=(omitted,),pre=150,wire=250,extra=extra,cost=1)
                require(all(t["opened"]//DAY!=omitted for t in b.ledger),"Unexpected order")
                ref = originals.pop((c,name,draw))
                results.append(dict(test=name,sample=draw,original_net=ref["net"],
                                    change=round(r["net"]-float(ref["net"]),6),**r))
    require(not originals,"Missing schedule")
    save("removed",results)
    summary = []
    for c in CASES:
        for name in ("jitter","extra"):
            g = [r for r in results if r["code"]==c and r["test"]==name]
            summary.append(dict(code=c,test=name,runs=len(g),positive=sum(x["net"]>0 for x in g),
                     median=round(median(t["net"] for t in g),6),worst=min(t["net"] for t in g),
                     best=max(t["net"] for t in g),max_dd=max(t["dd_pct"] for t in g),
                     profitable_both=sum(t["net"]>0 and float(t["original_net"])>0 for t in g)))
    save("removed-summary",summary)
    print("Removed-day schedules",len(results))


def gaptest():
    m,data = p.prepare(p.engine(sim.Source().bars,p.EXT_END))
    results = []
    for code in CASES:
        bare,options = p.study.options(p.REFS[code] if code.startswith("F") else code)
        base = p.Earlier if code.startswith("F") else p.EntryBook
        class Wrapped(base):
            def __init__(self,*args,**opts):
                super().__init__(*args,rule=options["rule"],test=options["test"],**opts)
        def checked(*args):
            return f.run(*args,book_type=Wrapped)
        views,count = inspect(m,data,checked,bare)
        results.extend(summarize(code,bps,views,count)[0] for bps in (50,100,200))
    save("gaps",results)
    print("Exposure repricing",len(results))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = dict(recheck=recheck,timing=timing,gaps=gaptest)
    parser.add_argument("job",choices=tasks)
    tasks[parser.parse_args().job]()
