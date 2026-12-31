"""Check overlap, adverse costs and older fixed-session outcomes after observing W6."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_climate import prepare,run,save,DOC,pace,DAY,require
from m1_climate_restore import analyze
from m1_climate_paths import calendar,summarize
import m1_scenarios as sim
import m1_execution_2025 as past
import numpy as np


def cases(m,data,start,end,**opts):
    result = [run(m,data,c,start,end,**opts)[0] for c in ("S06","P12")]
    return result+analyze(m,data,start,end,**opts)


def stress(batch):
    global prepared
    if "prepared" not in globals():
        prepared = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    return [dict(test="higher_cost_2026",first=first,**r) for n,first,_,a,z in batch
            for r in cases(*prepared,a,z,cost=2,spread=.32)]


def older():
    st = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    m,data = prepare(st)
    days = np.unique(m["time"]//DAY).tolist()
    return [dict(test="eligible_2025",first=pace.stamp(a*DAY)[:10],**r)
            for a,z in zip(days,days[41:]) for r in cases(m,data,a*DAY,(z+1)*DAY)]


def main():
    calendar_rows = pace.read("windows",DOC)+pace.read("restored-windows",DOC)
    codes = ("S06","P12","W6","W7")
    disjoint = []
    for code in codes:
        stop = ""
        for r in calendar_rows:
            if r["code"]==code and r["months"]=="2" and r["start"]>=stop:
                disjoint.append({k:r[k] for k in ("code","start","end_exclusive","balance","dd_pct")})
                stop = r["end_exclusive"]
    require(len(disjoint)==20,"Disjoint starts")
    save("disjoint",disjoint)
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    ps = [r for r in calendar(days,"L21") if r[0]==2]
    with ProcessPoolExecutor(max_workers=8,initializer=sim.init) as pool:
        results = [r for rows in pool.map(stress,[ps[i:i+8] for i in range(0,len(ps),8)]) for r in rows]
    results.extend(older())
    fields = dict.fromkeys(k for r in results for k in r)
    save("verification",[fields | r for r in results])
    summary = []
    for name,n in (("higher_cost_2026",189),("eligible_2025",39)):
        for code in codes:
            group = [t for t in results if t["code"]==code and t["test"]==name]
            require(len(group)==len({t["first"] for t in group})==n,"Window count")
            summary.append(dict(test=name,code=code,n=n,**summarize(group)))
    save("verification-summary",summary)


if __name__=="__main__":
    main()
