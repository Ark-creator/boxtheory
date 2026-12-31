"""Choose one hybrid candidate on 2025 and Feb-Jun 2026 only."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
from dataclasses import asdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_exposure4_study as old
from m1_exposure4_study import past,sim,engine,EXT_START,JULY,np
from m1_hybrid import RULES,TIERS,save,run,prepare,require,DOC


def inputs():
    older = prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
    early = prepare(engine(sim.SOURCE.bars,JULY))
    return (("older",older,past.START,past.END),("early",early,EXT_START,JULY))


def fit(models):
    datasets = inputs()
    rows = []
    for model in models:
        for name,data,a,z in datasets:
            for p in TIERS:
                for cost,opts in sim.COSTS.items():
                    t,_ = run(*data,model+"-"+p,a,z,**opts)
                    require(t["sessions"]==(80 if name=="older" else 106),"Sample")
                    rows.append(dict(phase=name,cost=cost,score=t["net"]/10-t["dd_pct"],**t))
    return rows


def rank(rows):
    table = []
    for model,rule in RULES.items():
        if rule is None:
            continue
        g = [t for t in rows if t["model"]==model]
        require(len(g)==len({(t["phase"],t["cost"],t["profile"])for t in g})==12,"Coverage")
        low = min(t["trades"] for t in g if t["cost"]=="base")
        swing = sum(t["swing_trades"] for t in g if t["cost"]=="base")
        trend = sum(t["trend_trades"] for t in g if t["cost"]=="base")
        values = [t["score"] for t in g]
        table.append(dict(model=model,**asdict(rule),min_trades=low,swing=swing,trend=trend,eligible=low>=15 and min(swing,trend)>0,
                  profitable=sum(t["net"]>0 for t in g),low=min(values),middle=median(values),
                  score=(min(values)+median(values))/2))
    table.sort(key=lambda r:(not r["eligible"],-r["score"],r["model"]))
    for i,r in enumerate(table):
        r["selected"] = i==0
    return table


if __name__=="__main__":
    parts = [tuple(RULES)[i::5] for i in range(5)]
    with ProcessPoolExecutor(5,initializer=sim.init)as pool:
        rows = [r for part in pool.map(fit,parts) for r in part]
    table = rank(rows)
    require(len(rows)==168,"Run count")
    if (DOC/"selection.csv").exists():
        from m1_hybrid import read
        require(read("selection")==[{k:str(v) for k,v in r.items()} for r in table],"Frozen table changed")
    save("development",rows)
    save("selection",table)
    print("Selected",table[0])
