"""Reconcile branch contributions and compare to the same exposure ceiling."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import read,save,chosen,BRANCHES,require,TIERS


def contributions():
    model = chosen()
    out = []
    for source,label in (("results","cost"),("long-results","cost"),("quotes/paths","scenario")):
        groups = defaultdict(list)
        for t in read(source):
            if t["model"]==model:
                groups[t["profile"],t[label],"All"].append(t)
                if "regime" in t:
                    groups[t["profile"],t[label],t["regime"]].append(t)
        for (p,c,reg),g in groups.items():
            for k in BRANCHES:
                v = [float(t[k+"_net"])for t in g]
                n = [int(t[k+"_trades"])for t in g]
                out.append(dict(source=source,profile=p,setting=c,market=reg,branch=k,accounts=len(g),
                        active=sum(x>0 for x in n),profitable=sum(x>0 for x in v),
                        mean_net=round(sum(v)/len(g),6),median_net=round(median(v),6),
                        trades=sum(n),mean_trades=round(sum(n)/len(g),6)))
    save("branches",out)


def matched():
    code = chosen()+"-P35"
    cap = chosen()+"D1-P35"
    g = {(r["cost"],r["path"]):r for r in read("results") if r["code"]==code}
    other = {(r["cost"],r["path"]):r for r in read("diagnostic") if r["code"]==cap}
    require(g.keys()==other.keys() and len(g)==1536,"Paired markets")
    def both(t):
        return min(float(t["first_net"]),float(t["second_net"]))>0
    out = []
    for cost in ("base","stress"):
        for regime in ("All",*sorted({t["regime"] for t in g.values()})):
            pairs = [(g[k],other[k])for k in g if k[0]==cost and regime in ("All",g[k]["regime"])]
            require(all(x["gold_pct"]==y["gold_pct"] and x["draw"]==y["draw"]for x,y in pairs),"Prices")
            net = [float(x["net"])-float(y["net"])for x,y in pairs]
            dd = [float(x["dd_pct"])-float(y["dd_pct"])for x,y in pairs]
            out.append(dict(cost=cost,market=regime,runs=len(pairs),higher_net=sum(x>0 for x in net),
                    lower_dd=sum(x<0 for x in dd),joint=sum(n>0 and d<0 for n,d in zip(net,dd)),
                    median_net_change=round(median(net),6),median_dd_change=round(median(dd),6),
                    blend_both=sum(both(x)for x,y in pairs),cap_both=sum(both(y)for x,y in pairs),
                    blend_median=round(median(float(x["net"])for x,y in pairs),6),
                    cap_median=round(median(float(y["net"])for x,y in pairs),6)))
    save("paired-cap",out)


def retention():
    d = {(t["phase"],t["code"]):t for t in read("history")+read("removals")}
    out = []
    for p in TIERS:
        for phase in ("base","stress","late","early","older"):
            x = d[phase,chosen()+"-"+p]
            for ref in ("U04","G15","G15D4")+((chosen()+"D1",)if p=="P35" else ()):
                y = d[phase,ref+"-"+p]
                before,after = float(y["net"]),float(x["net"])
                out.append(dict(profile=p,phase=phase,reference=ref,new_net=after,old_net=before,
                         change=round(after-before,6),retained_pct=round(after/before*100,4)if before>0 else "",
                         dd_change_pp=round(float(x["dd_pct"])-float(y["dd_pct"]),6)))
    save("retention",out)


if __name__=="__main__":
    contributions()
    matched()
    retention()
