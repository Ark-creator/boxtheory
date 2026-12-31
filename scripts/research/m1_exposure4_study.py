"""Continuous and rolling accounts for the B02/U04 exposure comparison."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
import argparse
import csv
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import m1_execution_2025 as past
import m1_scenarios as sim
from m1_lab import DAY,JULY,EXT_START,EXT_END,stamp,engine
from m1_exposure4 import prepare,run,CODES,DOC,f,read,save,require
from m1_short_months import calendar
from m1_stability import DOC as STUDY


def historical():
    return prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])


def continuous(part,run=run):
    older = historical()
    full = prepare(engine(sim.SOURCE.bars,EXT_END))
    rows,trades = [],[]
    for phase,data,a,z,opts in (("older",older,past.START,past.END,{}),
            ("base",full,EXT_START,EXT_END,{}),("late",full,JULY,EXT_END,{}),
            ("stress",full,EXT_START,EXT_END,sim.COSTS["stress"])):
        for c in part:
            r,b = run(*data,c,a,z,**opts)
            require(r["sessions"]==dict(older=80,base=231,late=125,stress=231)[phase],"Archive changed")
            rows.append(dict(phase=phase,**r))
            if phase=="base":
                trades.extend(dict(code=c,**dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))
                              for t in b.ledger)
    return rows,trades


def check(row,ref):
    require(all(row[k]==float(ref[k]) for k in ("net","dd_pct","trades","buys","sells")),
            "2% control changed")


def history(workers):
    n = min(workers,len(CODES))
    rows,details = [],[]
    with ProcessPoolExecutor(max_workers=n,initializer=sim.init) as pool:
        for part,trades in pool.map(continuous,[CODES[i::n] for i in range(n)]):
            rows.extend(part)
            details.extend(trades)
    refs = {(r["code"],r["phase"]):r for r in f.pace.read("candles",f.DOC)}
    for r in f.pace.read("limits",f.DOC):
        if r["phase"]=="combined" and not r["cap"]:
            refs[r["code"],"stress"] = r
    for r in rows:
        if r["profile"]=="P20":
            check(r,refs[r["model"],r["phase"]])
    require(len(rows)==len(CODES)*4,"Historical coverage")
    save("history",sorted(rows,key=lambda r:(r["phase"],CODES.index(r["code"]))))
    save("trades",details)
    print("Historical replays",len(rows),"trades",len(details),flush=True)


def group(chunk,run=run,codes=CODES):
    global CACHE
    if "CACHE" not in globals():
        CACHE = prepare(engine(sim.SOURCE.bars,EXT_END))
    return [dict(test=test,start=first,end_exclusive=stop,**run(*CACHE,c,a,z,**opts)[0])
            for n,first,stop,a,z in chunk for test,opts in
            ((("one",{}),) if n==1 else (("two",{}),("costs",sim.COSTS["stress"]))) for c in codes]


def windows(workers):
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    rows = []
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        for i,part in enumerate(pool.map(group,[periods[i:i+4] for i in range(0,len(periods),4)]),1):
            rows.extend(part)
            if i%20==0:
                print("Calendar chunks",i,flush=True)
    old = historical()
    days = np.unique(old[0]["time"]//DAY).tolist()
    for d,z in zip(days,days[41:]):
        for c in CODES:
            t,b = run(*old,c,d*DAY,(z+1)*DAY)
            require(t["sessions"]==42,"2025 session count")
            rows.append(dict(test="older",start=stamp(d*DAY)[:10],end_exclusive=stamp((z+1)*DAY)[:10],**t))
    refs = {}
    for k in ("windows","calendar-stress"):
        for r in f.pace.read(k,f.DOC):
            if r.get("period")=="older" and r["months"]=="1":
                continue
            test = ("costs" if k=="calendar-stress" else "older" if r["period"]=="older"
                    else "one" if r["months"]=="1" else "two")
            refs[r["code"],test,r["start"]] = r
    for t in rows:
        if t["profile"]=="P20":
            check(t,refs[t["model"],t["test"],t["start"]])
    require(len(rows)==len(CODES)*627,"Calendar count")
    selected = []
    for c in CODES:
        for test in ("two","costs"):
            date = ""
            for r in rows:
                if r["code"]==c and r["test"]==test and r["start"]>=date:
                    selected.append(r)
                    date = r["end_exclusive"]
    require(len(selected)==10*len(CODES),"Disjoint count")
    save("windows",rows)
    save("disjoint",selected)
    print("Calendar and older windows",len(rows),flush=True)


def sample(job,run=run,codes=CODES):
    i,k = job
    src = sim.SOURCE
    raw = sim.prices(src,src.draw(i),i,k)
    end = int((sim.DAYS[-1]+1)*DAY)
    data = prepare(engine(src.frames(raw),end))
    rows = []
    for code in codes:
        early = None
        for name,a,z,opts in (("sim21",sim.START,int(sim.DAYS[21])*DAY,{}),
                ("sim42",sim.START,end,{}),("harsh42",sim.START,end,sim.COSTS["stress"])):
            r,b = run(*data,code,a,z,**opts)
            require(r["sessions"]==(21 if name=="sim21" else 42),"Short path")
            if name=="sim21":
                early = b.ledger
            if name=="sim42":
                require([t for t in b.ledger if t["opened"]<int(sim.DAYS[21])*DAY]==early,
                        "Earlier trades changed")
            rows.append(dict(test=name,draw=i,regime=k,**r))
    return rows,dict(draw=i,regime=k,sha256=sim.fingerprint(raw))


def markets(workers,run=run,codes=CODES,save=save):
    hashes = {(int(x["replicate"]),x["regime"]):x["sha256"]
              for key in ("draws","pause/draws") for x in f.pace.read(key,STUDY)}
    paired = STUDY.parent/"m1-comparison-mt5-2026-12-27/paired-markets.csv"
    with paired.open(encoding="utf-8-sig",newline="") as src:
        refs = {(int(t["draw"]),t["regime"]):t for t in csv.DictReader(src)}
    jobs = [(i,k) for i in range(192,256) for k in sim.REGIMES]
    require(len(jobs)==len(hashes)==len(refs)==512,"Path count")
    rows,draws = [],[]
    with ProcessPoolExecutor(max_workers=workers,initializer=sim.init) as pool:
        draw = partial(sample,run=run,codes=codes)
        for j,(part,d) in enumerate(pool.map(draw,jobs),1):
            key = d["draw"],d["regime"]
            require(d["sha256"]==hashes.pop(key),"Unmatched market")
            ref = refs.pop(key)
            for t in part:
                if t["profile"]=="P20" and t["test"]=="sim42":
                    require(all(t[k]==float(ref[t["model"].lower()+"_"+("net_usd" if k=="net" else k)])
                                for k in ("net","dd_pct")),"Different 2% synthetic control")
            rows.extend(part)
            draws.append(d)
            if j%64==0:
                print("Paired markets",j,flush=True)
    require(not refs and not hashes and len(rows)==len(codes)*512*3,"Synthetic count")
    save("markets",rows)
    save("draws",draws)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = dict(history=history,windows=windows,markets=markets)
    parser.add_argument("job",choices=tasks)
    parser.add_argument("--workers",type=int,default=8)
    args = parser.parse_args()
    tasks[args.job](args.workers)
