"""Exploratory sensitivity to the maximum combined exposure after the paired study."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_frontier as test
import m1_frontier_quotes as q
import m1_execution_2025 as past
import m1_scenarios as sim
import numpy as np
from m1_lab import EXT_START, EXT_END, JULY, engine, require

LIMITS = (6,8,10,12,16,20)
SEEDS = ("B02","B18","U04","T04")


def case(task):
    global panels
    if "panels" not in globals():
        older = test.prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
        full = test.prepare(engine(sim.SOURCE.bars,EXT_END))
        panels = [("older",older,past.START,past.END,{}),("early",full,EXT_START,JULY,{}),
                  ("late",full,JULY,EXT_END,{}),("base",full,EXT_START,EXT_END,{}),
                  ("combined",full,EXT_START,EXT_END,dict(cost=2,spread=.32))]
    code,limit = task
    rows = []
    for phase,data,start,end,opts in panels:
        r,b = test.run(*data,code,start,end,gross_limit=limit,**opts)
        rows.append(dict(phase=phase,cap=limit,**r))
        if limit:
            require(max(t["gross_at_order"] for t in b.ledger)<=limit+test.EPS,"Order cap")
    return rows


def main():
    inputs = [(c,k) for c in SEEDS for k in (None,*LIMITS)]
    with ProcessPoolExecutor(max_workers=6,initializer=sim.init) as pool:
        rows = [t for group in pool.map(case,inputs) for t in group]
    m,quotes,days = q.source()
    candles,clock = q.build(m,quotes,days,range(len(days)),days,q.TICK_START)
    ctx = (*test.prepare(q.engine(candles,q.FINAL)),clock,days)
    for code,limit in inputs:
        for name in ("main","fast","slow"):
            t,b = q.simulate(ctx,code,gross_limit=limit,**q.prior.settings(name))
            rows.append(dict(phase=name,cap=limit,**t))
    by = {(t["code"],t["cap"],t["phase"]):t for t in rows}
    require(len(rows)==len(by)==len(inputs)*8,"Missing comparison")
    refs = {(t.get("phase") or t.get("scenario"),t["code"]):t
            for k in ("candles","quotes/controls") for t in test.pace.read(k,test.DOC)}
    for t in rows:
        c,k,p = t["code"],t["cap"],t["phase"]
        if p=="combined":
            continue
        if k is None:
            ref = refs[p,c]
        elif k in (6,10) and c in ("B02","B18"):
            ref = refs[p,("U" if c=="B02" else "T")+("01" if k==6 else "02")]
        else:
            continue
        require(all(t[x]==float(ref[x]) for x in ("net","dd_pct","trades")),"Control drift")
    summary = []
    for code,k in inputs:
        line = dict(code=code,cap=k,parent=test.parent(code))
        for phase in ("older","early","late","base","combined","main","fast","slow"):
            t = by[code,k,phase]
            parent = by[test.parent(code),None,phase]
            line[phase+"_net"] = t["net"]
            line[phase+"_dd"] = t["dd_pct"]
            line[phase+"_joint"] = t["net"]>parent["net"] and t["dd_pct"]<parent["dd_pct"]
        summary.append(line)
    test.save("limits",rows)
    test.save("limits-summary",summary)
    print("Exposure sensitivity",len(rows),"cases",flush=True)


if __name__=="__main__":
    main()
