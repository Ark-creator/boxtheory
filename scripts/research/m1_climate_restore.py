"""Post hoc replay restoring the original range signals in V6 and V7."""
from pathlib import Path
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
from m1_climate import run,save,prepare,pace,require
from m1_climate_history import history
from m1_climate_paths import COUNT,START_ID,summarize
from m1_climate_quotes import settings,SETTINGS
from m1_lab import FINAL,TICK_START,engine,QuoteClock,DAY,stamp


def restore(m,data):
    # Original range signals have priority in both new cases. Keep V1's
    # exclusion of extreme moves and the new trend entries unchanged.
    out = {}
    _,gated,_ = data["V1"]
    old = data["S06"][0][3]
    for code in ("V6","V7"):
        args,routed,info = data[code]
        meta = {t:replace(ctx,kind="original") if ctx.regime=="range" else ctx
                for t,ctx in info.items()}
        retained = {i:p for i,p in routed.items() if info[int(m["time"][i])].regime!="range"}
        adds = set(retained)-set(gated)
        strong = old | ({int(m["time"][i]) for i in adds} & args[3])
        plans = retained | gated
        require(all(meta[int(m["time"][i])].kind=="pullback" for i in adds) and
                not any(p.period==22 for p in plans.values()),"Unexpected sweep")
        out[code] = ((*args[:3],strong,args[4]),plans,meta)
    return out


def analyze(m,data,start,end,*,ledger=None,**opts):
    revised = restore(m,data)
    out = []
    for code in revised:
        row,b = run(m,revised,code,start,end,**opts)
        subset = [t for t in b.ledger if t["regime"]=="range"]
        out.append(dict(**row,parent=code,range_trades=len(subset),
                       range_net=round(sum(t["usd"] for t in subset),6)))
        out[-1]["code"] = "W"+code[1:]
        if ledger is not None:
            phase = "quotes_main" if b.clock else "base"
            ledger.extend(dict(code=out[-1]["code"],phase=phase,**dict(t,
                          opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                          cut_at=stamp(t["cut_at"]) if t["cut_at"] else None)) for t in b.ledger)
    return out


def controls():
    rows,ledger = [],[]
    for phase,(m,data),start,end,opts in history():
        result = analyze(m,data,start,end,ledger=ledger if phase=="base" else None,**opts)
        rows.extend(dict(phase=phase,**r) for r in result)
    bars,tape,_,_ = pace.history()
    m,data = prepare(engine(bars,FINAL))
    clock = QuoteClock(tape)
    for setting in SETTINGS:
        result = analyze(m,data,TICK_START,FINAL,clock=clock,ledger=ledger if setting=="main" else None,
                         **settings(setting))
        rows.extend(dict(phase="quotes_"+setting,**r) for r in result)
    save("restored",rows)
    save("restored-trades",ledger)
    for r in rows:
        print(r["phase"],r["code"],r["net"],r["dd_pct"],flush=True)


def market(task):
    rep,regime = task
    src = sim.SOURCE
    m = sim.prices(src,src.draw(rep),rep,regime)
    end = int((sim.DAYS[-1]+1)*DAY)
    z,data = prepare(engine(src.frames(m),end))
    return [dict(replicate=rep,regime=regime,**r) for r in analyze(z,data,sim.START,end)]


def synthetic():
    jobs = [(rep,k) for rep in range(START_ID,START_ID+COUNT) for k in sim.REGIMES]
    with ProcessPoolExecutor(max_workers=9,initializer=sim.init) as pool:
        rows = [r for g in pool.map(market,jobs) for r in g]
    require(len(rows)==len(jobs)*2,"Incomplete restored market set")
    save("restored-paths",rows)
    save("restored-summary",[dict(code=c,paths=len(jobs),**summarize([r for r in rows if r["code"]==c]))
                             for c in ("W6","W7")])


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part",choices=("controls","synthetic"))
    (controls if ap.parse_args().part=="controls" else synthetic)()
