"""Reconcile actual cash differences by size and altered entry lists."""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_qexposure import read,save,require,BENCH

PAIRS = (("X48",""),("X60",""),("X80",""),("C48",""),("C48","X48"),("C48","X80"))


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
                bigger=sum(float(a[k]['lots'])>float(b[k]['lots'])for k in common),
                smaller=sum(float(a[k]['lots'])<float(b[k]['lots'])for k in common),
                added=len(a)-len(common),removed=len(b)-len(common),added_net=round(new,6),
                removed_net=round(old,6),size_effect=round(sum(changes),6),other_fills=round(new-old,6))


def main():
    accounts = defaultdict(dict)
    history = {(r["phase"],r["cost"],r["model"]):r for r in read("history")}
    for t in read("trades"):
        key = t["phase"],t["cost"],t["code"].split("-")[0]
        require(t["opened"] not in accounts[key],"More than one fill per signal")
        accounts[key][t["opened"]] = t
    effects = []
    for phase in ("older","early","base","late"):
        for cost in ("base","stress"):
            for p in BENCH:
                for a,b in PAIRS:
                    k,l = (phase,cost,p+a),(phase,cost,p+b)
                    tag = dict(phase=phase,cost=cost,parent=p,model=p+a,against=p+b)
                    row = compare(accounts[k],accounts[l],tag,float(history[k]["net"])-float(history[l]["net"]))
                    row["drawdown_delta"] = round(float(history[k]["dd_pct"])-float(history[l]["dd_pct"]),6)
                    effects.append(row)
    require(len(effects)==144,"Missing exposure comparison")
    save("effects",effects)


if __name__=="__main__":
    main()
