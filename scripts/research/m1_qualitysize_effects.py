"""Reconcile actual cash differences and isolate size selection on a frozen ledger."""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_qualitysize import read,save,require,BENCH

PAIRS = (("U",""),("Q",""),("R",""),("Q","U"),("R","U"),("R","Q"))


def compare(a,b,tag,delta):
    # Entry times are unique per account. Open/close, bracket and fill prices must match.
    common = sorted(a.keys()&b.keys())
    changes = []
    for k in common:
        x,y = a[k],b[k]
        require(all(x[f]==y[f] for f in ("side","kind","entry","original_sl","tp","closed",
                "exit","reason","quality","adverse")),"Unmatched price or signal on a shared order")
        diff = (float(x["lots"])-float(y["lots"]))*float(y["usd"])/float(y["lots"])
        require(abs(diff-(float(x["usd"])-float(y["usd"])))<1e-6,"Changed cash per lot")
        changes.append(diff)
    new = sum(float(a[k]["usd"])for k in a.keys()-b.keys())
    old = sum(float(b[k]["usd"])for k in b.keys()-a.keys())
    require(abs(delta-new+old-sum(changes))<1e-5,"Cash attribution mismatch")
    return dict(**tag,delta=round(delta,6),shared=len(common),identical_entries=a.keys()==b.keys(),
                added=len(a)-len(common),removed=len(b)-len(common),added_net=round(new,6),
                removed_net=round(old,6),size_effect=round(sum(changes),6),other_fills=round(new-old,6))


def frozen(trades,tag):
    # Keep the parent fills and risk state fixed. This allocation diagnostic permits
    # fractional units, with no new lot rounding, compounding or quantity constraints.
    outcomes = []
    for t in trades:
        quality = int(t["quality"])
        weak = t["m5"]!=t["side"] or (t["m15"] if t["side"]=="1" else t["m30"])!=t["side"]
        cut = t["adverse"]=="True" or quality<=1
        weights = {"":1.,"U":.75,"Q":.5 if cut else .75 if quality==2 else 1.}
        weights["R"] = 1.5 if weak and float(t["factor"])==.5 and weights["Q"]==1. else weights["Q"]
        outcomes.append((float(t["usd"]),float(t["planned"]),weights))
    total_risk = sum(p for _,p,_ in outcomes)
    require(total_risk>0,"Missing parent risk")
    for suffix in ("","U","Q","R"):
        risk = sum(p*w[suffix] for _,p,w in outcomes)
        net = sum(v*w[suffix] for v,_,w in outcomes)
        share = risk/total_risk
        equal = share*sum(v for v,_,_ in outcomes)
        yield dict(**tag,model=tag["parent"]+suffix,trades=len(outcomes),
                   planned_risk_sum=round(risk,6),share_of_parent=round(share,8),
                   frozen_net=round(net,6),same_risk_uniform_net=round(equal,6),
                   selection_effect=round(net-equal,6),net_per_100_planned=round(100*net/risk,6))


def main():
    effects,weights,quality = [],[],[]
    accounts = defaultdict(dict)
    totals = {(x["phase"],x["cost"],x["model"]):float(x["net"]) for x in read("history")}
    for t in read("trades"):
        key = t["phase"],t["cost"],t["code"].split("-")[0]
        require(t["opened"] not in accounts[key],"More than one fill")
        accounts[key][t["opened"]] = t
    for phase in ("older","early","late","base"):
        for cost in ("base","stress"):
            for p in BENCH:
                tag = dict(phase=phase,cost=cost,parent=p)
                entries = accounts[phase,cost,p].values()
                weights.extend(frozen(entries,tag))
                for bucket in ("most_reduced","middle","full"):
                    g = [t for t in entries if ("most_reduced" if t["adverse"]=="True" or int(t["quality"])<=1
                        else "middle" if int(t["quality"])==2 else "full")==bucket]
                    risk = sum(float(t["planned"])for t in g)
                    net = sum(float(t["usd"])for t in g)
                    quality.append(dict(**tag,bucket=bucket,trades=len(g),won=sum(float(t["usd"])>0 for t in g),
                        net=round(net,6),planned_risk_sum=round(risk,6),
                        net_per_100_planned=round(100*net/risk,6) if risk else None))
                for new,old in PAIRS:
                    a,b = (phase,cost,p+new),(phase,cost,p+old)
                    effects.append(compare(accounts[a],accounts[b],dict(**tag,model=p+new,
                            against=p+old),totals[a]-totals[b]))
    require(len(effects)==144 and len(weights)==96 and len(quality)==72,"Missing pairs")
    save("effects",effects)
    save("frozen",weights)
    save("quality",quality)
    print("Reconciled",len(effects),"changes and",len(weights),"fixed ledgers")


if __name__=="__main__":
    main()
