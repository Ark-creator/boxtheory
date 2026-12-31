"""Calendar restarts and matched quote sensitivity for exploratory W6/W7."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_scenarios as sim
from m1_climate import prepare,save,pace,require,DAY,DOC
from m1_climate_restore import analyze
from m1_climate_quotes import (build,draws,source,settings,SESSIONS,PATH_TESTS,FINAL)
from m1_climate_paths import calendar,summarize,COUNT,START_ID


def windows(batch):
    global cached
    if "cached" not in globals():
        cached = prepare(pace.engine(sim.SOURCE.bars,pace.EXT_END))
    return [dict(months=n,start=date,end_exclusive=stop,**r) for n,date,stop,a,z in batch
            for r in analyze(*cached,a,z)]


def market(task):
    rep,k = task
    src = sim.SOURCE
    bars = src.frames(sim.prices(src,src.draw(rep),rep,k))
    m,data = prepare(pace.engine(bars,int((sim.DAYS[-1]+1)*DAY)))
    return [dict(replicate=rep,regime=k,cost=cost,**r) for cost,opts in sim.COSTS.items()
            for n in sim.HORIZONS
            for r in analyze(m,data,sim.START,int((sim.DAYS[n-1]+1)*DAY),**opts)]


def quotes():
    m,quotes,days = source()
    rows = []
    for name,picks in draws(days):
        candles,clock = build(m,quotes,days,picks,SESSIONS,FINAL)
        z,inputs = prepare(pace.engine(candles,SESSIONS[-1]+DAY))
        for n,cases in PATH_TESTS.items():
            for setting in cases:
                rows.extend(dict(path=name,scenario=setting,**settings(setting),**row) for row in
                            analyze(z,inputs,SESSIONS[0],SESSIONS[n-1]+DAY,clock=clock,**settings(setting)))
        del clock
    require(len(rows)==160,"Quote coverage")
    save("restored-quotes",rows)
    save("restored-quote-summary",[dict(code=c,scenario=setting,sessions=n,paths=16,
        **summarize([r for r in rows if (r["code"],r["sessions"],r["scenario"])==(c,n,setting)]))
        for c in ("W6","W7") for n,cases in PATH_TESTS.items() for setting in cases])


def candles():
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = calendar(days,"L21")
    with ProcessPoolExecutor(max_workers=11,initializer=sim.init) as pool:
        runs = [r for rs in pool.map(windows,[periods[i:i+10] for i in range(0,len(periods),10)]) for r in rs]
        require(len(runs)==798,"Calendar coverage")
        save("restored-windows",runs)
        save("restored-calendar",[dict(code=c,months=n,windows=len(group),**summarize(group))
             for c in ("W6","W7") for n in (1,2)
             for group in ([r for r in runs if (r["code"],r["months"])==(c,n)],)])
        print("Checked calendar",flush=True)
        jobs = [(rep,k) for rep in range(START_ID,START_ID+COUNT) for k in sim.REGIMES]
        results = [r for rs in pool.map(market,jobs) for r in rs]
    check = {(t["replicate"],t["regime"],t["code"]):t for t in pace.read("restored-paths",DOC)}
    for r in results:
        if r["sessions"]==42 and r["cost"]=="base":
            ref = check[str(r["replicate"]),r["regime"],r["code"]]
            require(abs(float(ref["balance"])-r["balance"])<1e-6,"Restored scenario changed")
    save("restored-scenarios",results)
    summary = []
    for code in ("W6","W7"):
        for regime in ("All",*sim.REGIMES):
            for n in sim.HORIZONS:
                for cost in sim.COSTS:
                    g = [r for r in results if (r["code"],r["sessions"],r["cost"])==(code,n,cost)
                         and (regime=="All" or r["regime"]==regime)]
                    require(len(g)==(len(jobs) if regime=="All" else COUNT),"Market coverage")
                    summary.append(dict(code=code,sessions=n,regime=regime,cost=cost,paths=len(g),**summarize(g)))
    save("restored-scenarios-summary",summary)


if __name__=="__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part",choices=("candles","quotes"))
    (candles if ap.parse_args().part=="candles" else quotes)()
