"""Exploratory comparison after selection. Matched long-block simulations for reduced size vs a veto."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04shield_long as test
from m1_u04shield import read,save,chosen,require


def main():
    name = chosen()+"D4"
    old = {(int(t["draw"]),t["regime"]):t for t in read("long-draws")}
    ref = {(int(t["draw"]),t["regime"],t["model"],t["cost"]):t for t in read("long-results")
           if t["model"] in test.BENCH}
    rows = []
    jobs = [(i,k,name)for i in range(test.FIRST,test.FIRST+test.N)for k in range(len(test.REGIMES))]
    with ProcessPoolExecutor(6,initializer=test.init)as pool:
        for d,part in pool.map(test.simulate,jobs):
            require(old.pop((d["draw"],d["regime"]))["sha256"]==d["sha256"],"Changed price history")
            for t in part:
                if t["model"]==name:
                    rows.append(t)
                else:
                    control = ref.pop((t["draw"],t["regime"],t["model"],t["cost"]))
                    require(all(t[k]==float(control[k])for k in ("net","dd_pct","trades")),"Reference changed")
    require(len(rows)==768 and not old and not ref,"Incomplete data")
    save("long-diagnostic",rows)
    summaries = []
    for sample in ("results","long-results","diagnostic","long-diagnostic"):
        data = read(sample)
        model = name if "diagnostic" in sample else chosen()
        for cost in test.sim.COSTS:
            for reg in ("All",*test.REGIMES):
                g = [r for r in data if r["cost"]==cost and r["model"]==model and
                     r["profile"]=="P35" and reg in ("All",r["regime"])]
                require(len(g)==(32 if sample.startswith("long") else 64)*(12 if reg=="All" else 1),
                        "Wrong paired sample size")
                net = [float(t["net"])for t in g]
                fixed = [v+float(t["fee_spread_slip"]) for t,v in zip(g,net)]
                summaries.append(dict(source=sample,model=model,cost=cost,regime=reg,runs=len(g),
                    positive=sum(v>0 for v in net),both=sum(min(float(t["first_net"]),float(t["second_net"]))>0
                            for t in g),median=round(median(net),6),median_dd=round(median(float(t["dd_pct"])for t in g),6),
                    without_cost_median=round(median(fixed),6),became_positive=sum(x<=0<y for x,y in zip(net,fixed))))
    save("sensitivity",summaries)


if __name__=="__main__":
    main()
