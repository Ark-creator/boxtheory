"""Replay independent account restarts and measure changes in individual trades."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18size import votes
from m1_qualitysize import parent,control,DAY,BENCH,save,read,require,panel,run,stamp,prepare
from m1_u04blend_fit import past,sim,np,early,engine,EXT_START,JULY
from m1_lab import EXT_END


def full():
    return prepare(engine(sim.SOURCE.bars,EXT_END))


def periods():
    yield "older",prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0]),past.START,past.END
    yield "early",prepare(engine(early(),JULY)),EXT_START,JULY
    data = full()
    yield "late",data,JULY,EXT_END
    yield "base",data,EXT_START,EXT_END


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
                            ("quality",t["quality"]),("adverse",t["adverse"]),("restored",t["restored"]),("kind",t["kind"]),("factor",t["factor"]),("votes",t["votes"]),("ceiling",t["ceiling"]),("flags",t["flags"] or "clear"),("exit",t["reason"]),("all","all")):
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


from concurrent.futures import ProcessPoolExecutor


def main():
    sim.init()
    codes = panel()
    rows,trades,windows,stops = [],[],[],[]
    refs = {(t["phase"],t["cost"],t["code"]):t for t in control.read("history") if t["model"] in BENCH}
    for phase,data,a,z in periods():
        for cost,opts in sim.COSTS.items():
            for code in codes:
                r,b = run(*data,code,a,z,**opts)
                require(r["sessions"]==dict(older=80,early=106,late=125,base=231)[phase],"Coverage")
                if r["model"] in BENCH:
                    ref = refs[phase,cost,code]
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
    print("Historical checks complete",flush=True)
    with ProcessPoolExecutor(2) as pool:
        windows = [row for g in pool.map(window_part,[codes[i::2]for i in range(2)])for row in g]
    summarize(windows,codes)


def window_part(codes):
    sim.init()
    data,a,z = full(),JULY,EXT_END
    windows = []
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY)if a<=d*DAY<z]
    prior = {(r["start"],r["cost"],r["model"]):r for r in control.read("windows") if r["model"] in BENCH}
    for i,(left,right) in enumerate(zip(days,days[41:])):
        for code in codes:
            for cost,opts in sim.COSTS.items():
                r,b = run(*data,code,left,right+DAY,**opts)
                start = stamp(left)[:10]
                if r["model"] in BENCH:
                    prev = prior[start,cost,r["model"]]
                    require(all(float(prev[k])==r[k]for k in ("net","dd_pct","trades")),"Restart changed")
                first = round(sum(t["usd"]for t in b.ledger if t["closed"]<days[i+21]),6)
                require(r["sessions"]==42,"Restart length")
                windows.append(dict(start=start,last=stamp(right)[:10],cost=cost,disjoint=i%42==0,
                                 first_net=first,second_net=round(r["net"]-first,6),**r))
    return windows


def summarize(windows,codes):
    require(len(windows)==2016,"Window coverage")
    save("windows",windows)
    out = []
    for cost in sim.COSTS:
        for code in codes:
            g = [r for r in windows if (r["code"],r["cost"])==(code,cost)]
            ref = [r for r in windows if (r["code"],r["cost"])==(parent(code.split("-")[0])+"-P35",cost)]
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
