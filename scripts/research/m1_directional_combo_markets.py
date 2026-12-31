"""Fresh five-day block draws for a fixed, exploratory Bear and BuyRisk combination."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__ in ("__main__","__mp_main__"):
    def offline(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline price replays only")
    sys.addaudithook(offline)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"

import numpy as np
import m1_directional as core
from m1_directional_markets import q,recent,mid,Watched,DAY,stamp,require

DOC = core.DOC/"combo"
FIRST = 354000
NAMES = ("E03Q","Bear","BuyRisk","BearRisk")


def inputs(data,name):
    m,group = data
    if name=="BearRisk":
        return (m,dict(group,BuyRisk=group["Bear"])),"BuyRisk"
    return data,name


def play(job):
    rep,k = job
    src = q.sim.SOURCE
    draw = src.draw(rep)
    m,changes = q.market(src,draw,rep,k)
    study = q.engine(src.frames(m),q.END)
    days,n = np.unique(m["time"][study.f.i]//DAY,return_counts=True)
    require(np.array_equal(days,q.DAYS) and np.all(n==600),"Decision coverage")
    data = core.prepare(study)
    sample = rep==FIRST
    if sample:
        prefix = core.prepare(q.engine(src.frames(m[m["time"]<q.HALF]),q.HALF))
    tag = dict(design="short",draw=rep,regime=q.REGIMES[k],sha256=q.sim.fingerprint(m))
    manifest = dict(**tag,decision_sessions=len(days),changes=changes,
                    dates=" ".join(stamp(src.slices[i]["time"][0])[:10] for i in draw[-1]))
    rows = []
    for name in NAMES:
        feed,engine = inputs(data,name)
        bear = name in ("Bear","BearRisk")
        half = name in ("BuyRisk","BearRisk")
        require(feed[1][engine] is data[1]["Bear" if bear else "E03Q"],"Signal stream")
        for cost,opts in q.sim.COSTS.items():
            t,curve,tr = q.paths.replay(feed,"P35",cost,runner=core.run,model=engine,book_type=Watched)
            for x in tr:
                scale = .5 if half and x["side"]==1 else 1.
                require(x["side_scale"]==scale and x["gross_at_order"]<=x["ceiling"]+1.e-6
                        and x["ceiling"]<=4*scale+1.e-6 and x["trail_eligible"] and
                        (x["trail_trigger"],x["trail_distance"])==(1.75,2.) and
                        x["opened"]%DAY//3600 in (9,10,11,15,16,17,18),"Sizing, time or trail")
                if bear and x["side"]==-1:
                    require(x["body"]<0 and x["m5"]==-1 and -1 in (x["m15"],x["m30"]),
                            "Unconfirmed sell")
            if sample:
                early,code = inputs(prefix,name)
                r,b = core.run(*early,code+"-P35",q.START,q.HALF,**opts)
                require(b.ledger==[x for x in tr if x["opened"]<q.HALF] and
                        abs(r["balance"]-curve[20])<1.e-5,"Early trades changed")
            require(t["buys"]+t["sells"]==len(tr) and
                    (t["stopout"] or abs(t["buy_net"]+t["sell_net"]-t["net"])<2.e-6),
                    "Directional totals")
            rows.append(dict(**tag,code=name+"-P35",model=name,**t,prefix_check=int(sample),
                             inactive=int(not tr and not t["stopout"]),
                             active_sessions=len({x["opened"]//DAY for x in tr})))
    return manifest,rows


def summaries(rows):
    accounts = {(r["model"],r["cost"],r["sha256"]):r for r in rows}
    require(len(accounts)==len(rows),"Duplicate replay")
    result = []
    for regime in ("All",*q.REGIMES):
        ids = sorted({r["sha256"] for r in rows if regime in ("All",r["regime"])})
        require(len(ids)==(384 if regime=="All" else 32),"Missing histories")
        for name in NAMES:
            a,b = [[accounts[name,c,i] for i in ids] for c in ("base","stress")]
            s = dict(model=name,code=name+"-P35",design="short",regime=regime,runs=len(ids),
                parent="E03Q",positive=sum(x["net"]>0 for x in a),high_positive=sum(x["net"]>0 for x in b),
                both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                halves_both_costs=sum(min(t[f] for t in pair for f in ("first_net","second_net"))>0
                                      for pair in zip(a,b)),
                median=mid(x["net"] for x in a),high_median=mid(x["net"] for x in b),
                worst_dd=max(t["dd_pct"] for t in a+b),worst_net=min(t["net"] for t in a+b),
                max_flat=max(t["peak_flat"] for t in a+b),hits=sum(t["peak_flat"]>=4000 for t in a+b),
                stopouts=sum(t["stopout"] for t in a+b))
            for cost,group in (("base",a),("stress",b)):
                s[cost+"_inactive"] = sum(t["inactive"] for t in group)
                for key in ("trades","buys","sells","buy_net","sell_net","active_sessions","dd_pct"):
                    s[cost+"_median_"+key] = mid(t[key] for t in group)
            for ref in NAMES[:3]:
                tag = "" if ref=="E03Q" else "vs_"+ref+"_"
                gains,dual = [],[]
                for c,group in (("base",a),("stress",b)):
                    ctl = [accounts[ref,c,i] for i in ids]
                    diff = [x["net"]-u["net"] for x,u in zip(group,ctl)]
                    s[tag+c+"_median_change"] = mid(diff)
                    gains.append(diff)
                    dual.append([d>0 and x["dd_pct"]<u["dd_pct"] for d,x,u in zip(diff,group,ctl)])
                s["ahead_"+(ref if tag else "parent")+"_both"] = sum(min(v)>0 for v in zip(*gains))
                s["behind_"+(ref if tag else "parent")+"_both"] = sum(max(v)<0 for v in zip(*gains))
                s[tag+"joint_both"] = sum(all(v) for v in zip(*dual))
            result.append(s)
    return result


def main():
    hashes,dates,_ = q.archived()
    prior = list(recent())+core.read("prices")
    require(len(prior)==2880 and set(q.sim.COSTS)=={"base","stress"},"History or costs")
    hashes = hashes.union(x["sha256"] for x in prior)
    dates = dates.union(x["dates"] for x in prior)
    jobs = [(i,k) for i in range(FIRST,FIRST+32) for k in range(12)]
    prices,rows = [],[]
    with ProcessPoolExecutor(5,initializer=q.sim.init) as pool:
        for p,r in pool.map(play,jobs):
            require(p["sha256"] not in hashes and p["dates"] not in dates,"Prior sequence or fingerprint")
            prices.append(p)
            rows.extend(r)
            if len(prices)==1 or len(prices)%96==0:
                print(len(prices),"of 384",flush=True)
    require(len({p["sha256"] for p in prices})==384 and len({p["dates"] for p in prices})==32 and
            len(rows)==3072 and sum(r["prefix_check"] for r in rows)==96,"Missing runs")
    stats = summaries(rows)
    DOC.mkdir(exist_ok=True)
    for label,items in (("prices",prices),("results",rows),("summary",stats)):
        core.j.f.pace.save(label,items,DOC)
    for s in stats[:4]:
        print(s["model"],s["both_costs"],s["median"],s["high_median"],s["worst_dd"],flush=True)


if __name__=="__main__":
    main()
