"""Confirm one fixed time exclusion on fresh offline, paired 42-session paths."""
import os
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median

if __name__ in ("__main__","__mp_main__"):
    def offline(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline replays only")
    sys.addaudithook(offline)
    os.environ["OPENBLAS_NUM_THREADS"]="1"

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_levelentry_markets as q
from m1_levelentry_hours import MODELS,entry,restrict,save,require

FIRST,SECOND = 346000,347000
SKIPS = ("none","12-15")


def long_init():
    # Configure the reused sampler only inside isolated, long-block workers.
    q.long_init()
    q.SECOND = SECOND
    used = q.archived()[2]
    for row in entry.read("prices"):
        if row["design"]=="long":
            d = row["dates"].split()
            used.add((d[0],d[21]))


def play(job):
    rep,k = job
    src = q.sim.SOURCE
    long = rep>=SECOND
    draw = q.draw(src,rep) if long else src.draw(rep)
    m,changes = q.market(src,draw,rep,k)
    study = q.engine(src.frames(m),q.END)
    days,n = np.unique(m["time"][study.f.i]//q.DAY,return_counts=True)
    require(np.array_equal(days,q.DAYS) and np.all(n==600),"Decision coverage")
    sample = rep in (FIRST,SECOND)
    data = entry.prepare(study)
    if sample:
        early = entry.prepare(q.engine(src.frames(m[m["time"]<q.HALF]),q.HALF))
    tag = dict(design="long" if long else "short",draw=rep,
               regime=q.REGIMES[k],sha256=q.sim.fingerprint(m))
    manifest = dict(**tag,decision_sessions=len(days),changes=changes,
                    dates=" ".join(q.stamp(src.slices[i]["time"][0])[:10] for i in draw[-1]))
    rows = []
    for skip in SKIPS:
        selected = data if skip=="none" else restrict(data,skip)
        if sample:
            prefix = early if skip=="none" else restrict(early,skip)
        for name in MODELS:
            for cost,opts in q.sim.COSTS.items():
                t,curve,tr = q.paths.replay(selected,"P35",cost,runner=entry.run,
                                            model=name,book_type=q.Watched)
                require(all(x["session"]!=skip and (skip=="none" or
                            not 12<=x["opened"]%q.DAY//3600<15) for x in tr),"Excluded fill")
                if sample:
                    r,b = entry.run(*prefix,name+"-P35",q.START,q.HALF,**opts)
                    require(b.ledger==[x for x in tr if x["opened"]<q.HALF] and
                            abs(r["balance"]-curve[20])<1.e-5,"First half changed")
                rows.append(dict(**tag,model=name,skip=skip,prefix_check=int(sample),**t))
    return manifest,rows


def summarize(rows):
    stats = []
    for name in MODELS:
        ref = {(r["sha256"],r["cost"]):r["net"] for r in rows
               if r["model"]==name and r["skip"]=="none"}
        for skip in SKIPS:
            a,b = [[r for r in rows if (r["model"],r["skip"],r["cost"])==(name,skip,c)]
                   for c in ("base","stress")]
            require(len(a)==len(b)==576 and len(ref)==1152 and
                    all(x["sha256"]==y["sha256"] for x,y in zip(a,b)),"Unpaired")
            stats.append(dict(model=name,skip=skip,paths=len(a),
                both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                positive=sum(t["net"]>0 for t in a),high_positive=sum(t["net"]>0 for t in b),
                median=round(median(t["net"] for t in a),6),
                high_median=round(median(t["net"] for t in b),6),
                halves_both_costs=sum(min(t[f] for t in pair for f in ("first_net","second_net"))>0
                                      for pair in zip(a,b)),
                max_flat=max(t["peak_flat"] for t in a+b),worst_dd=max(t["dd_pct"] for t in a+b),
                hits=sum(t["peak_flat"]>=4000 for t in a+b),stopouts=sum(t["stopout"] for t in a+b),
                ahead_parent_both=sum(all(t["net"]>ref[t["sha256"],t["cost"]] for t in pair)
                                      for pair in zip(a,b))))
    return stats


def main():
    require(MODELS==("E03Q","UE48") and set(q.sim.COSTS)=={"base","stress"},"Changed panel")
    hashes,dates,_ = q.archived()
    active = entry.read("prices")
    hashes = hashes.union(r["sha256"] for r in active)
    dates = dates.union(r["dates"] for r in active)
    prices,rows = [],[]
    for start,n,init in ((FIRST,32,q.sim.init),(SECOND,16,long_init)):
        jobs = [(i,k) for i in range(start,start+n) for k in range(12)]
        with ProcessPoolExecutor(5,initializer=init) as pool:
            for p,result in pool.map(play,jobs):
                require(p["sha256"] not in hashes and p["dates"] not in dates,"Reused prices")
                prices.append(p)
                rows.extend(result)
                if len(prices)%96==0:
                    print(len(prices),"of 576 paired prices",flush=True)
    require(len({p["sha256"] for p in prices})==576 and len({p["dates"] for p in prices})==48
            and len(rows)==4608 and sum(t["prefix_check"] for t in rows)==192,"Coverage")
    stats = summarize(rows)
    for label,items in (("prices",prices),("results",rows),("summary",stats)):
        save("confirm-"+label,items)
    for row in stats:
        print(row,flush=True)


if __name__=="__main__":
    main()
