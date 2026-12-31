"""Fill missing benchmarks on the exact 42-session prices from three offline tests."""
from pathlib import Path
from collections import Counter
from statistics import median,mean
from concurrent.futures import ProcessPoolExecutor
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_j18size as size
import m1_j18turn as turn
import m1_faswitch as switch
from m1_j18size_markets import Watched,prepare,run,require,DAY,engine,paths,sim,market,END,REGIMES,long_init
from m1_scenarios_market import SEED,PRICES,DAYS
import numpy as np

DOC = size.ROOT/"docs/research/m1-matched-mt5-2026-12-27"
SOURCES = (size,turn,switch)
CODES = size.panel()
COSTS = tuple(sim.COSTS)


def save(name,rows):
    size.j.f.pace.save(name,rows,DOC)


def read(name):
    return size.j.f.pace.read(name,DOC)


def init():
    long_init()
    global dates
    dates = {size.stamp(day["time"][0])[:10]:i for i,day in enumerate(sim.SOURCE.slices)}


def original_draw(src,days):
    # Reconstruct long draws directly from the archived ordered day list.
    idx = np.array([dates[d]for d in days.split()])
    bars = [src.slices[i] for i in idx]
    m = np.concatenate(bars)
    n = np.array(list(map(len,bars)))
    day = np.repeat(np.arange(42),n)
    first = np.cumsum(n)-n
    prev = np.r_[0.,m["close"][:-1]]
    prev[first] = src.before[idx]
    delta = np.log(np.stack([m[k]for k in PRICES])/prev)
    m["time"] = DAYS[day]*DAY+m["time"]%DAY
    return m,delta,day,n,first,idx


def fill(job):
    source,manifest,codes = job
    src = sim.SOURCE
    rep = int(manifest["draw"])
    ix = REGIMES.index(manifest["regime"])
    plan = src.draw(rep) if manifest["design"]=="short" else original_draw(src,manifest["dates"])
    m,_ = market(src,plan,rep,ix)
    require(sim.fingerprint(m)==manifest["sha256"],"Price fingerprint mismatch")
    data = prepare(engine(src.frames(m),END))
    rows = []
    for code in codes:
        for cost in COSTS:
            t,_,tr = paths.replay(data,"P35",cost,runner=run,model=code.split("-")[0],book_type=Watched)
            require(t["stopout"] or all(not x["ceiling"] or x["gross_at_order"]<=x["ceiling"]+1e-6 for x in tr),"Position size")
            rows.append(dict(source=source,sha256=manifest["sha256"],design=manifest["design"],
                       draw=manifest["draw"],regime=manifest["regime"],code=code,**t))
    return rows


def main():
    jobs = []
    for source in SOURCES[1:]:
        available = {t["code"]for t in source.read("results")}
        missing = tuple(k for k in CODES if k not in available)
        for i,r in enumerate(source.read("prices")):
            # Reproduce J18 on the first path of each regime in each design.
            check = ("J18-P35",)if int(r["draw"])%1000==0 else ()
            jobs.append((source.__name__,r,missing+check))
    require(len(jobs)==1152,"Coverage")
    rows = []
    for design,setup in (("short",sim.init),("long",init)):
        selection = [j for j in jobs if j[1]["design"]==design]
        with ProcessPoolExecutor(5,initializer=setup) as pool:
            for i,group in enumerate(pool.map(fill,selection),1):
                rows.extend(group)
                if i%96==0:
                    print(i,design,"paths validated",flush=True)
    save("additional",rows)
    print(len(rows),"additional runs",flush=True)


if __name__=="__main__":
    main()
