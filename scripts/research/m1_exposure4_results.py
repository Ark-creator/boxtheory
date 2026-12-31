"""Independent reconciliation, matched risk comparisons, and account milestones."""
from collections import defaultdict,Counter
from statistics import median,mean
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import m1_scenarios as sim
from m1_exposure4 import CODES,BASE,DOC,read,save,stamp,DAY,require,unpack

COUNTS = dict(one=210,two=189,older=39,costs=189,sim21=512,sim42=512,harsh42=512)


def summary(code,test,by,ref):
    require(len(by)==COUNTS[test] and by.keys()==ref.keys(),"Paired coverage")
    net = [float(t["net"]) for t in by.values()]
    dd = [float(t["dd_pct"]) for t in by.values()]
    gain = [float(t["net"])-float(ref[k]["net"]) for k,t in by.items()]
    drop = [float(ref[k]["dd_pct"])-float(t["dd_pct"]) for k,t in by.items()]
    return dict(code=code,test=test,runs=len(by),profitable=sum(x>0 for x in net),flat=net.count(0.),
                median=round(median(net),6),average=round(mean(net),6),worst=min(net),best=max(net),
                max_dd=max(dd),median_dd=round(median(dd),6),dd20=sum(d>=20 for d in dd),
                dd30=sum(d>=30 for d in dd),dd50=sum(d>=50 for d in dd),
                lost_half=sum(x<=-500 for x in net),doubled=sum(x>=1000 for x in net),
                touched=sum(int(t["first_hit_day"])>0 for t in by.values()),
                finished=sum(x>=3000 for x in net),peak_flat=max(float(t["peak_flat"]) for t in by.values()),
                ahead=sum(x>0 for x in gain),joint=sum(x>0 and y>0 for x,y in zip(gain,drop)),
                median_net_change=round(median(gain),6),median_dd_increase=round(-median(drop),6))


def windows(codes=CODES,read=read,save=save,unpack=unpack):
    groups = defaultdict(dict)
    for file,keys in (("windows",("start",)),("markets",("draw","regime"))):
        for t in read(file):
            bucket = groups[t["code"],t["test"]]
            key = tuple(t[k] for k in keys)
            require(key not in bucket and abs(float(t["balance"])-1000-float(t["net"]))<1e-5 and
                    (float(t["peak_flat"])>=4000)==(int(t["first_hit_day"])>0),
                    "Duplicate or unreconciled account")
            bucket[key] = t
    require(len(groups)==len(codes)*len(COUNTS),"Sample coverage")
    rows = [summary(c,test,groups[c,test],groups[unpack(c)[0]+"-P20",test])
            for c in codes for test in COUNTS]
    save("summary",rows)
    strata = []
    for (code,test),group in groups.items():
        if test not in ("sim42","harsh42"):
            continue
        for regime in sim.REGIMES:
            subset = [v for (i,r),v in group.items() if r==regime]
            require(len(subset)==64,"Market type")
            net = [float(x["net"]) for x in subset]
            strata.append(dict(code=code,test=test,regime=regime,profitable=sum(x>0 for x in net),
                          runs=len(net),median=round(median(net),6),worst=min(net),best=max(net),
                          max_dd=max(float(t["dd_pct"]) for t in subset)))
    save("regimes",strata)


def history(codes=CODES,read=read,save=save,unpack=unpack):
    refs = {r["code"]:r for r in read("history") if r["phase"]=="base"}
    ledger = read("trades")
    days = [stamp(int(d*DAY))[:10] for d in np.unique(sim.Source().bars["M1"]["time"]//DAY)]
    out,daily = [],[]
    for c in codes:
        base,p = unpack(c)
        ref = refs[c]
        trades = [t for t in ledger if t["code"]==c]
        events,cash,day_net,counts = Counter(),Counter(),Counter(),Counter()
        risk = []
        for t in trades:
            side,lots,entry,exit,stop,basis,amount = map(float,(t["side"],t["lots"],t["entry"],
                      t["exit"],t["original_sl"],t["basis"],t["usd"]))
            unit = abs(entry-stop)+.17
            planned = float(t["planned"])
            x = planned*100/basis
            require(abs(lots*(side*(exit-entry)-.07)-amount)<1e-6 and
                    abs(unit*lots-planned)<1e-6 and 0<x<=float(t["tier"])+1e-6 and
                    x<=p.ticket+1e-6 and float(t["portfolio_pct"])<=p.book+1e-6 and
                    float(t["projected_day_pct"])>=-p.daily-1e-6,"Independent order check")
            risk.append(x)
            a,z = t["opened"],t["closed"]
            events[a]+=1
            events[z]-=1
            cash[z]+=amount
            day_net[z[:10]]+=amount
            counts[z[:10]]+=1
        active,equity = 0,1000.
        hits = {}
        for minute in sorted(events):
            active += events[minute]
            equity += cash[minute]
            if active==0:
                for target in (2000,3000,4000):
                    if equity>=target:
                        hits.setdefault(target,minute)
        end = 1000.
        moves = []
        for i,d in enumerate(days,1):
            delta = day_net[d]
            pct = 100*delta/end
            moves.append(pct)
            end+=delta
            daily.append(dict(code=c,session=i,date=d,trades=counts[d],net=round(delta,6),
                              balance=round(end,6),change_pct=round(pct,6)))
        day = days.index(hits[4000][:10])+1 if 4000 in hits else 0
        require(day==int(ref["first_hit_day"]) and not active and abs(equity-end)<1e-6
                and abs(end-float(ref["balance"]))<1e-6 and len(trades)==int(ref["trades"]),
                "Cash or target discrepancy")
        out.append(dict(code=c,trades=len(trades),balance=round(end,6),
                   profit_per_dd=round((end-1000)/10/float(ref["dd_pct"]),6),
                   first_2x=hits.get(2000),first_3x=hits.get(3000),first_4x=hits.get(4000),
                   session_4x=day,mean_risk=round(mean(risk),6),median_risk=round(median(risk),6),
                   near_ceiling=sum(x>=p.ticket-.05 for x in risk),max_risk=round(max(risk),6),
                   worst_day_pct=round(min(moves),6),worst_day=days[moves.index(min(moves))],
                   down_4=sum(x<=-4 for x in moves),winning_days=sum(x>0 for x in moves)))
    save("milestones",out)
    save("daily",daily)


if __name__=="__main__":
    history()
    if "--history-only" not in sys.argv:
        windows()
