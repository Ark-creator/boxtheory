"""Follow-up after inspection. Separate day-scale volatility from directional drift."""
from concurrent.futures import ProcessPoolExecutor
from statistics import median
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
import numpy as np

from m1_scenarios_market import validate

# Keep direction of sampled innovations fixed across all four cases.
CASES = (("Smaller moves",.7,0.),("Larger moves",1.35,0.),
         ("Positive drift",1.,.006),("Negative drift",1.,-.006))


def run(rep):
    src = sim.SOURCE
    m,r,group,size,first,_ = src.draw(rep)
    out = []
    for name,k,slope in CASES:
        tmp = m.copy()
        log_r = r*k
        log_r[3] += slope/size[group]
        vals = np.round(src.last*np.exp(log_r+np.r_[0.,log_r[3,:-1].cumsum()]),2)
        tmp["open"],tmp["close"] = vals[0],vals[3]
        tmp["high"],tmp["low"] = vals.max(axis=0),vals.min(axis=0)
        validate(tmp)
        z,data = sim.prepare(src.frames(tmp),int((sim.DAYS[-1]+1)*sim.DAY),42)
        for code in sim.CODES:
            for cost in sim.COSTS:
                row,_ = sim.run(z,data,code,sim.DAYS,cost)
                out.append(dict(scenario=name,replicate=rep,scale=k,drift=slope,
                                gold_pct=round(100*(tmp["close"][-1]/src.last-1),6),**row))
    return out


def main():
    ref = {(int(t["replicate"]),t["code"],t["cost"]):float(t["balance"])
           for t in sim.pace.read("paths",sim.DOC) if t["regime"]=="Mixed blocks" and t["sessions"]=="42"}
    with ProcessPoolExecutor(max_workers=8,initializer=sim.init) as pool:
        rows = [row for replicate in pool.map(run,range(sim.REPS)) for row in replicate]
    table = []
    for name,k,slope in CASES:
        for code in sim.CODES:
            for cost in sim.COSTS:
                g = [t for t in rows if (t["scenario"],t["code"],t["cost"])==(name,code,cost)]
                sim.require(len(g)==len({t["replicate"] for t in g})==sim.REPS,"Missing sample")
                b = [t["balance"] for t in g]
                dif = [t["balance"]-ref[t["replicate"],code,cost] for t in g]
                table.append(dict(scenario=name,code=code,cost=cost,scale=k,drift=slope,n=len(g),
                    profits=sum(v>1000 for v in b),worst=min(b),median=round(median(b),6),best=max(b),
                    median_trades=median(t["trades"] for t in g),
                    beat_mixed=sum(v>0 for v in dif),median_change=round(median(dif),6),
                    worst_dd=max(t["dd_pct"] for t in g),
                    max_closed=max(t["peak_closed"] for t in g),touched=sum(t["hit_flat"] for t in g),
                    finished=sum(t["finished"] for t in g)))
    sim.pace.save("sensitivity",rows,sim.DOC)
    sim.pace.save("sensitivity-summary",table,sim.DOC)
    print("Paired follow-up",len(rows),"accounts")


if __name__=="__main__":
    main()
