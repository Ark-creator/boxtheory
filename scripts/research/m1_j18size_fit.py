"""Precommitted ranking of a common rule across the three maximum position sizes."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard_fit import inputs,sim,np
from m1_j18size import DOC,read,save,ADAPT,RULES,require,run,DAY,stamp,panel


def evaluate(phase):
    sim.init()
    _,data,a,z = next(x for x in inputs() if x[0]==phase)
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY) if a<=int(d)*DAY<z]
    chunks = [days]+[days[i:i+20] if i+40<=len(days) else days[i:] for i in range(0,len(days)-19,20)]
    require(len(days)==(80 if phase=="older" else 106) and sum(chunks[1:],[])==days,"Training dates")
    rows = []
    for i,g in enumerate(chunks):
        for code in panel():
            for trial in (RULES if code.startswith("A") else (None,)):
                for cost,opts in sim.COSTS.items():
                    t,_ = run(*data,code,g[0],g[-1]+DAY,trial=trial,**opts)
                    require(t["sessions"]==len(g),"Coverage")
                    rows.append(dict(trial=trial or "reference",block=i,phase=phase,cost=cost,
                                     start=stamp(g[0])[:10],last=stamp(g[-1])[:10],**t))
    return rows


def rank(rows):
    idx = {(r["trial"],r["model"],r["phase"],r["block"],r["cost"]):r for r in rows}
    require(len(idx)==len(rows)==924,"Missing trials")
    out = []
    for name,rule in RULES.items():
        full = [r for r in rows if r["trial"]==name and r["block"]==0]
        low = min(r["trades"]for r in full if r["cost"]=="base")
        peak = max(r["dd_pct"]for r in full)
        early = min(idx[name,m,"early",0,"base"]["net"]for m in ADAPT)
        boosted = min(sum(t["above_four"] for t in full if t["model"]==m)for m in ADAPT)
        eligible = (low>=30 and peak<20 and boosted>0 and
                    early>=.8*idx["reference","J18","early",0,"base"]["net"])
        both = joint = 0
        pnl = []
        for m in ADAPT:
            for phase,n in (("older",4),("early",5)):
                for i in range(1,n+1):
                    profit = []
                    for c in sim.COSTS:
                        r = idx[name,m,phase,i,c]
                        fixed = idx["reference","F"+m[1:],phase,i,c]
                        profit.append(r["net"])
                        joint += r["net"]>fixed["net"] and r["dd_pct"]<fixed["dd_pct"]
                    pnl.extend(profit)
                    both += min(profit)>0
        out.append(dict(model=name,**vars(rule),eligible=eligible,min_trades=low,min_boosted=boosted,
                   worst_dd=peak,early_min=early,positive_both=both,joint=joint,
                   tail=round(sum(sorted(pnl)[:6])/6,6),total=round(sum(r["net"] for r in full),6)))
    out.sort(key=lambda t:(not t["eligible"],-t["positive_both"],-t["joint"],-t["tail"],-t["total"],t["model"]))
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
