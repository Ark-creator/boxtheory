"""Matched MT5 offline replays for T01A against the original 2% control."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import argparse
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_exposure4_study as paired
import m1_exposure4_results as results
from m1_t01a import DAY,CODES,stamp,run,unpack,read,save,require,f


def controls(rows,source,keys):
    ref = {tuple(t[k] for k in keys):t for t in f.pace.read(source,paired.STUDY)
           if t["code"]=="T01A" and t.get("phase")!="early"}
    for t in rows:
        if t["profile"]=="P20":
            paired.check(t,ref.pop(tuple(t[k] for k in keys)))
    require(not ref,"Missing archived control")


def history(workers):
    rows,trades = [],[]
    n = min(workers,len(CODES))
    with ProcessPoolExecutor(n,initializer=paired.sim.init) as pool:
        for part,ledger in pool.map(partial(paired.continuous,run=run),[CODES[i::n] for i in range(n)]):
            rows.extend(part)
            trades.extend(ledger)
    controls(rows,"history",("phase",))
    require(len(rows)==len(CODES)*4,"Missing account")
    save("history",sorted(rows,key=lambda t:(t["phase"],t["code"])))
    save("trades",trades)
    results.history(CODES,read,save,unpack)
    print(len(rows),"accounts and",len(trades),"trades reconciled")


def windows(workers):
    periods = paired.calendar(np.unique(paired.sim.Source().bars["M1"]["time"]//DAY).tolist(),"L21")
    chunks = [periods[i:i+4] for i in range(0,len(periods),4)]
    replay = partial(paired.group,run=run,codes=CODES)
    with ProcessPoolExecutor(workers,initializer=paired.sim.init) as pool:
        rows = [row for chunk in pool.map(replay,chunks) for row in chunk]
    old = paired.historical()
    days = np.unique(old[0]["time"]//DAY).tolist()
    for d,z in zip(days,days[41:]):
        for c in CODES:
            t,_ = run(*old,c,d*DAY,(z+1)*DAY)
            require(t["sessions"]==42,"2025 session count")
            rows.append(dict(test="older",start=stamp(d*DAY)[:10],end_exclusive=stamp((z+1)*DAY)[:10],**t))
    controls(rows,"windows",("test","start","end_exclusive"))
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
    print(len(rows),"windows matched")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=("history","windows","markets","summary"))
    parser.add_argument("--workers",type=int,default=5)
    args = parser.parse_args()
    if args.job=="markets":
        paired.markets(args.workers,run,CODES,save)
    elif args.job=="summary":
        results.windows(CODES,read,save,unpack)
    else:
        {"history":history,"windows":windows}[args.job](args.workers)
