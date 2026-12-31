"""Secondary consistency test. Only July onward supplies the 42 simulated sessions."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04shield as old
from m1_u04blend import breakdown,BENCH,chosen,run,prepare,read,save,require,DAY,stamp
from m1_u04blend_fit import early,JULY
from m1_u04blend_markets import Guarded,paths,sim,engine,REGIMES,market,END
from m1_scenarios_market import SEED,PRICES,DAYS

FIRST = 322000
N = 32


def draw(src,rep):
    # Match the original calendar weekday of the first bar of each 21-session segment.
    starts = [i for i in range(106,len(src.slices)-20) if src.slices[i]["time"][0]>=JULY]
    pairs = [(i,j)for i in starts for j in starts if abs(i-j)>=21 and
             all((src.slices[k]["time"][0]//DAY-DAYS[d])%7==0 for d,k in [(0,i),(21,j)])]
    previous = {(x['first'],x['second'])for x in old.read('long-draws')}
    labels = {i:stamp(src.slices[i]['time'][0])[:10]for i in starts}
    pairs = [(a,b)for a,b in pairs if (labels[a],labels[b])not in previous]
    rng = np.random.default_rng([SEED,FIRST,2])
    subset = rng.choice(len(pairs),size=N,replace=False)
    a,b = pairs[int(subset[rep-FIRST])]
    indices = np.r_[a:a+21,b:b+21]
    pieces = [src.slices[i] for i in indices]
    require(len(set(indices))==42 and min(part["time"][0]for part in pieces)>=JULY,"Block leak")
    raw = np.concatenate(pieces)
    n = np.array(list(map(len,pieces)))
    day = np.repeat(np.arange(42),n)
    first = np.cumsum(n)-n
    prev = np.r_[0.,raw["close"][:-1]]
    prev[first] = src.before[indices]
    delta = np.log(np.stack([raw[k] for k in PRICES])/prev)
    raw["time"] = DAYS[day]*DAY + raw["time"]%DAY
    return raw,delta,day,n,first,indices


def init():
    sim.init()
    src = sim.SOURCE
    src.bars = early()
    src.last = float(src.bars["M1"]["close"][-1])


def simulate(job):
    rep,k,model = job
    src = sim.SOURCE
    plan = draw(src,rep)
    m,_ = market(src,plan,rep,k)
    data = prepare(engine(src.frames(m),END))
    item = dict(draw=rep,regime=REGIMES[k],sha256=sim.fingerprint(m),
                first=stamp(src.slices[plan[-1][0]]["time"][0])[:10],
                second=stamp(src.slices[plan[-1][21]]["time"][0])[:10])
    rows = []
    for name in (*BENCH,model):
        for cost in sim.COSTS:
            t,_,tr = paths.replay(data,"P35",cost,runner=run,model=name,book_type=Guarded)
            rows.append(dict(draw=rep,regime=REGIMES[k],model=name,**t,**breakdown(tr)))
    return item,rows


def main():
    model = chosen()
    jobs = [(i,k,model)for i in range(FIRST,FIRST+N)for k in range(len(REGIMES))]
    manifest,rows = [],[]
    with ProcessPoolExecutor(5,initializer=init)as pool:
        for i,(item,result) in enumerate(pool.map(simulate,jobs),1):
            manifest.append(item)
            rows.extend(result)
            if i%96==0:
                print(i,"long-block paths",flush=True)
    require(len({x["sha256"]for x in manifest})==len(jobs)
            and len({(x["first"],x["second"])for x in manifest})==N,"Draw count")
    table = []
    for name in (*BENCH,model):
        for cost in sim.COSTS:
            for regime in ("All",*REGIMES):
                g = [t for t in rows if t["model"]==name and t["cost"]==cost and regime in ("All",t["regime"])]
                require(len(g)==(len(jobs) if regime=="All" else N),"Test coverage")
                net = [t["net"]for t in g]
                table.append(dict(model=name,cost=cost,regime=regime,runs=len(g),
                      profitable=sum(x>0 for x in net),inactive=sum(not x["trades"] for x in g),
                      both_positive=sum(min(x["first_net"],x["second_net"])>0 for x in g),
                      median=round(median(net),6),worst=min(net),best=max(net),
                      median_dd=round(median(x["dd_pct"]for x in g),6),max_dd=max(x["dd_pct"]for x in g)))
    save("long-draws",manifest)
    save("long-results",rows)
    save("long-summary",table)


if __name__=="__main__":
    main()
