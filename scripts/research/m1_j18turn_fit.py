"""Precommitted ranking of a common rule for reversal and breakout entries."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard_fit import inputs,sim,np
from m1_j18turn import enrich, DOC,read,save,ADAPT,RULES,require,run,DAY,stamp,panel


def evaluate(phase):
    sim.init()
    _,data,a,z = next(x for x in inputs() if x[0]==phase)
    data = enrich(data)
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY) if a<=int(d)*DAY<z]
    chunks = [days]+[days[i:i+20] if i+40<=len(days) else days[i:] for i in range(0,len(days)-19,20)]
    require(len(days)==(80 if phase=="older" else 106) and sum(chunks[1:],[])==days,"Training dates")
    rows = []
    for i,g in enumerate(chunks):
        for code in panel():
            for trial in (RULES if code.startswith("T") else ("W01",) if code.startswith("C") else (None,)):
                for cost,opts in sim.COSTS.items():
                    t,_ = run(*data,code,g[0],g[-1]+DAY,trial=trial,**opts)
                    require(t["sessions"]==len(g),"Coverage")
                    rows.append(dict(trial=trial if code.startswith("T") else "reference",block=i,phase=phase,cost=cost,
                                     start=stamp(g[0])[:10],last=stamp(g[-1])[:10],**t))
    return rows


def rank(rows):
    idx = {(r["trial"],r["model"],r["phase"],r["block"],r["cost"]):r for r in rows}
    require(len(idx)==len(rows)==638,"Missing experiments")
    out = []
    for name,rule in RULES.items():
        full = [r for r in rows if r["trial"]==name and r["block"]==0]
        peak = max(t["dd_pct"]for t in full)
        low = min(sum(r["above_four"] for r in full if r["model"]==m and r["cost"]=="base")for m in ADAPT)
        eligible = low>=10 and peak<=20.
        higher = positive = 0
        changes = []
        for m in ADAPT:
            for phase,n in (("older",4),("early",5)):
                for i in range(1,n+1):
                    net,delta = [],[]
                    for cost in sim.COSTS:
                        r = idx[name,m,phase,i,cost]
                        ref = idx["reference","C04",phase,i,cost]
                        net.append(r["net"])
                        delta.append(round(r["net"]-ref["net"],6))
                    higher += min(delta)>0
                    positive += min(net)>0
                    changes.extend(delta)
        out.append(dict(model=name,**vars(rule),eligible=eligible,minimum_raised=low,worst_dd=peak,
            ahead_both=higher,positive_both=positive,tail=round(sum(sorted(changes)[:6])/6,6),
            total=round(sum(r["net"]for r in full),6)))
    out.sort(key=lambda t:(not t["eligible"],-t["ahead_both"],-t["positive_both"],-t["tail"],
                           -t["total"],t["model"]))
    for i,t in enumerate(out):
        t["selected"] = i==0
    return out


if __name__=="__main__":
    with ProcessPoolExecutor(2) as pool:
        rows = [t for chunk in pool.map(evaluate,("older","early"))for t in chunk]
    table = rank(rows)
    if (DOC/"selection.csv").exists():
        require(read("selection")==[{k:str(v) for k,v in r.items()}for r in table],"Frozen selection changed")
    save("development",rows)
    save("selection",table)
    print(table[0])
