"""Reconcile each path and measure U04 consistency across matched markets."""
from pathlib import Path
from collections import defaultdict
from statistics import median,mean
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04future import REGIMES,PROFILES,N,FIRST,read,save,require,sim,np

def both(t):
    return t["first_net"]>0 and t["second_net"]>0


def summarize(rows,regime,p,cost):
    v = [t["net"] for t in rows]
    dd = [t["dd_pct"] for t in rows]
    require(len(v)==N*(len(REGIMES) if regime=="All" else 1),"Incomplete group")
    out = dict(regime=regime,profile=p,cost=cost,runs=len(v),
        profitable=sum(x>0 for x in v),flat=v.count(0),first_positive=sum(t["first_net"]>0 for t in rows),
        second_positive=sum(t["second_net"]>0 for t in rows),both_positive=sum(map(both,rows)),
        median=median(v),average=mean(v),p05=float(np.quantile(v,.05)),p95=float(np.quantile(v,.95)),
        worst=min(v),best=max(v),median_dd=median(dd),max_dd=max(dd),
        dd20=sum(x>=20 for x in dd),dd30=sum(x>=30 for x in dd),
        hit_4x=sum(t["first_hit_day"]>0 for t in rows),finished_4x=sum(x>=3000 for x in v),
        hit_2x=sum(t["peak_flat"]>=2000 for t in rows),best_flat=max(t["peak_flat"] for t in rows),
        max_end=max(t["balance"] for t in rows),median_trades=median(t["trades"] for t in rows),
        median_gold=median(t["gold_pct"] for t in rows),min_gold=min(t["gold_pct"] for t in rows),
        max_gold=max(t["gold_pct"] for t in rows),median_first=median(t["first_net"] for t in rows),
        median_second=median(t["second_net"] for t in rows),min_ticket_pct=min(t["worst_ticket_pct"] for t in rows),
        over4=sum(t["losses_over4"]>0 for t in rows),gap_stop_paths=sum(t["gap_stops"]>0 for t in rows),
        stopouts=sum(t["stopout"] for t in rows),median_buy=median(t["buy_net"] for t in rows),
        median_sell=median(t["sell_net"] for t in rows))
    return {k:round(x,6) if isinstance(x,float) else x for k,x in out.items()}


def main():
    paths = read("draws")
    require(len(paths)==len(set(x["sha256"] for x in paths))==len(REGIMES)*N,"Path hashes")
    draws = {(int(x["draw"]),x["regime"]):x for x in paths}
    blocks = set()
    for i in range(FIRST,FIRST+N):
        items = [draws[i,k] for k in REGIMES]
        require(len(set(x["block_starts"]for x in items))==1,"Pairing")
        require(items[8]["shocks"]==items[9]["shocks"] and len(items[8]["shocks"].split())==9,"Jumps")
        blocks.add(items[0]["block_starts"])
    require(len(blocks)==N,"Draw uniqueness")
    daily = defaultdict(list)
    for item in read("daily"):
        daily[item["path"]].append(item)
    raw = read("results")
    require(len(raw)==len(paths)*6 and len(daily)==len(paths),"Account count")
    groups = defaultdict(list)
    matched = {}
    for x in raw:
        p,c,reg,path = (x[k] for k in ("profile","cost","regime","path"))
        t = {k:float(v) for k,v in x.items() if k not in ("profile","cost","regime") and v!=""}
        require(draws[int(x["draw"]),reg]["path"]==path and (path,p,c) not in matched,"Key")
        d = daily[path]
        require([int(z["session"]) for z in d]==list(range(1,43)),"Calendar")
        curve = np.asarray([1000.]+[float(z[p+"_"+c]) for z in d])
        peaks = np.maximum.accumulate(curve)
        require(abs(float(d[-1]["gold"])-100-t["gold_pct"])<1e-5 and
                abs(float(d[20]["gold"])-100-t["gold_first_pct"])<1e-5 and
                abs(curve[21]-1000-t["first_net"])<1e-5 and
                abs(curve[-1]-curve[21]-t["second_net"])<1e-5 and
                abs(curve[-1]-t["balance"])<1e-5 and abs(curve[-1]-1000-t["net"])<1e-5 and
                np.max(100*(peaks-curve)/peaks)<=t["dd_pct"]+1.e-5 and
                t["buys"]+t["sells"]==t["trades"] and (t["stopout"] or
                abs(t["buy_net"]+t["sell_net"]-t["net"])<1.e-5) and
                t["peak_flat"]+1.e-5>=max(curve) and ((t["peak_flat"]>=4000)==(t["first_hit_day"]>0)),
                "Path reconciliation")
        groups["All",p,c].append(t)
        groups[reg,p,c].append(t)
        matched[path,p,c] = t
    summary,paired = [],[]
    for k in ("All",*REGIMES):
        for p in PROFILES:
            for c in sim.COSTS:
                g = groups[k,p,c]
                summary.append(summarize(g,k,p,c))
            pairs = [(x,matched[str(int(x["path"])),p,"stress"]) for x in groups[k,p,"base"]]
            paired.append(dict(regime=k,profile=p,runs=len(pairs),
                both_costs_positive=sum(x["net"]>0 and y["net"]>0 for x,y in pairs),
                both_halves_both_costs=sum(both(x) and both(y) for x,y in pairs),
                positive_to_loss=sum(x["net"]>0 and y["net"]<0 for x,y in pairs),
                median_stress_change=round(median(y["net"]-x["net"] for x,y in pairs),6),
                worst_drawdown=max(max(x["dd_pct"],y["dd_pct"]) for x,y in pairs)))
    save("summary",summary)
    save("cost-pairs",paired)
    print("Reconciled",len(raw),"accounts and",len(daily)*42,"market days")


if __name__=="__main__":
    main()
