"""Replay independent account restarts and measure changes in individual trades."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18size import ADAPT, DAY,BENCH,chosen,save,read,require,j,panel,run,stamp,votes
from m1_u04blend_history import periods,sim,np


def fills(code,b,cost,phase):
    for t in b.ledger:
        ctx = b.info[t["opened"]]
        yield dict(code=code,cost=cost,phase=phase,votes=votes(ctx,t["side"]),
                   **dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))


def contributions(trades):
    table = []
    groups = defaultdict(list)
    for t in trades:
        if t["phase"]!="base":
            continue
        for measure,key in (("month",t["opened"][:7]),("side",t["side"]),("branch",t["branch"]),
                            ("votes",t["votes"]),("ceiling",t["ceiling"]),("exit",t["reason"]),("all","all")):
            groups[t["code"],t["cost"],measure,key].append(t)
    for (code,cost,measure,key),g in groups.items():
        by_day = defaultdict(float)
        for t in g:
            by_day[t["opened"][:10]]+=t["usd"]
        net = sum(by_day.values())
        table.append(dict(code=code,cost=cost,measure=measure,key=key,trades=len(g),
                          won=sum(r["usd"]>0 for r in g),days=len(by_day),net=round(net,6),
                          no_best_three=round(net-sum(sorted(by_day.values(),reverse=True)[:3]),6)))
    save("contributions",table)


def matching(trades,name):
    out = []
    for phase in ("base","late"):
        for cost in sim.COSTS:
            def locate(code):
                g = [x for x in trades if (x["phase"],x["cost"],x["code"])==(phase,cost,code)]
                index = {(x["opened"],x["side"],x["kind"]):x for x in g}
                require(len(index)==len(g),"Duplicate entry")
                return index
            ref = locate("J18-P35")
            new = locate(name+"-P35")
            total = 0.
            for label,keys in (("both",ref.keys()&new.keys()),("j18_only",ref.keys()-new.keys()),
                               ("adaptive_only",new.keys()-ref.keys())):
                if label=="both":
                    require(all(ref[k]["entry"]==new[k]["entry"] and ref[k]["exit"]==new[k]["exit"]
                                for k in keys),"Unexpected fill price change")
                a = sum(ref[k]["usd"]for k in keys if k in ref)
                b = sum(new[k]["usd"]for k in keys if k in new)
                total += b-a
                out.append(dict(model=name,phase=phase,cost=cost,group=label,trades=len(keys),ref=round(a,6),
                                adaptive=round(b,6),change=round(b-a,6)))
            require(abs(total-sum(t["usd"]for t in new.values())+sum(t["usd"]for t in ref.values()))<1.e-5,
                    "Changed total")
    return out


from concurrent.futures import ProcessPoolExecutor


def main():
    sim.init()
    codes = panel()
    rows,trades,windows,stops = [],[],[],[]
    refs = {(t["phase"],t["code"]):t for t in j.read("exits-history")+j.read("history")}
    selected, = [x["model"]for x in read("selection")if x["selected"]=="True"]
    training = {(t["phase"],t["cost"],t["code"]):t for t in read("development")if t["block"]=="0" and t["trial"] in ("reference",selected)}
    for phase,data,a,z in periods():
        if phase=="stress":
            continue
        for cost,opts in sim.COSTS.items():
            for code in codes:
                r,b = run(*data,code,a,z,**opts)
                if phase in ("older","early"):
                    ref = training[phase,cost,code]
                elif code.split("-")[0] in ("U04","J18") and (cost=="base" or phase=="base"):
                    ref = refs["stress" if cost=="stress" else phase,code]
                else:
                    ref = None
                if ref:
                    require(all(r[k]==float(ref[k])for k in ("net","trades","dd_pct","peak_gross")),
                            "History changed")
                rows.append(dict(phase=phase,cost=cost,**r))
                trades.extend(fills(code,b,cost,phase))
                if phase=="base":
                    stops.extend(dict(code=code,cost=cost,**t) for t in b.moves)
    save("history",rows)
    save("trades",trades)
    save("stops",stops)
    contributions(trades)
    save("matched",[r for name in ADAPT for r in matching(trades,name)])
    print("Historical checks complete",flush=True)
    with ProcessPoolExecutor(3) as pool:
        windows = [row for g in pool.map(window_part,[codes[i::3]for i in range(3)])for row in g]
    summarize(windows,codes)


def window_part(codes):
    sim.init()
    _,data,a,z = next(p for p in periods() if p[0]=="late")
    windows = []
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY)if a<=d*DAY<z]
    prior = {(r["start"],r["cost"],r["model"]):r for r in j.read("exits-windows")+j.read("windows")
            if r["phase"]=="late" and r["profile"]=="P35"}
    for i,(left,right) in enumerate(zip(days,days[41:])):
        for code in codes:
            for cost,opts in sim.COSTS.items():
                r,b = run(*data,code,left,right+DAY,**opts)
                start = stamp(left)[:10]
                if r["model"] in ("U04","J18"):
                    old = prior[start,cost,r["model"]]
                    require(all(float(old[k])==r[k]for k in ("net","dd_pct","trades")),"Restart changed")
                first = round(sum(t["usd"]for t in b.ledger if t["closed"]<days[i+21]),6)
                require(r["sessions"]==42,"Restart length")
                windows.append(dict(start=start,last=stamp(right)[:10],cost=cost,disjoint=i%42==0,
                                 first_net=first,second_net=round(r["net"]-first,6),**r))
    return windows


def summarize(windows,codes):
    require(len(windows)==1512,"Window coverage")
    save("windows",windows)
    out = []
    for cost in sim.COSTS:
        for code in codes:
            g = [r for r in windows if (r["code"],r["cost"])==(code,cost)]
            ref = [r for r in windows if (r["code"],r["cost"])==("J18-P35",cost)]
            separate = [t for t in g if t["disjoint"]]
            net = [r["net"]for r in g]
            out.append(dict(cost=cost,code=code,runs=len(g),positive=sum(v>0 for v in net),
                both=sum(min(t["first_net"],t["second_net"])>0 for t in g),
                median=round(median(net),6),worst=min(net),best=max(net),
                worst_dd=max(t["dd_pct"]for t in g),disjoint=len(separate),
                separate_wins=sum(t["net"]>0 for t in separate),
                higher_net=sum(x["net"]>y["net"]for x,y in zip(g,ref)),
                joint=sum(x["net"]>y["net"]and x["dd_pct"]<y["dd_pct"]for x,y in zip(g,ref))))
    save("window-summary",out)


if __name__=="__main__":
    main()
