"""Rank only on 2025 and pre-July 2026 prices, including early-history stress draws."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
from dataclasses import asdict
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_exposure4_study import past,sim,engine,EXT_START,JULY,np
from m1_u04blend import RULES,TIERS,save,read,run,prepare,require,DOC
from m1_u04future import REGIMES,market,START,END,HALF
from m1_scenarios_market import FRAMES

FIRST = 320000
N = 16


def early():
    src = sim.SOURCE
    return {k:v[v["time"]+FRAMES.get(k,60)<=JULY]for k,v in src.bars.items()}


def inputs():
    older = prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])
    first = prepare(engine(early(),JULY))
    return (("older",older,past.START,past.END),("early",first,EXT_START,JULY))


def init():
    sim.init()
    src = sim.SOURCE
    src.bars = early()
    m = src.bars["M1"]
    src.slices = src.slices[:106]
    src.before = src.before[:106]
    src.last = float(m["close"][-1])
    require(np.array_equal(np.concatenate(src.slices),m) and
        all(max(v["time"])<JULY for v in src.bars.values()),"Development dates")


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


def training(job):
    rep,k = job
    src = sim.SOURCE
    draw = src.draw(rep)
    require(max(draw[-1])<106,"Late training block")
    m,_ = market(src,draw,rep,k)
    data = prepare(engine(src.frames(m),END))
    rows = []
    for name in RULES:
        for cost,opts in sim.COSTS.items():
            t,b = run(*data,name+"-P35",START,END,**opts)
            require(t["sessions"]==42,"Calendar")
            one = round(sum(x["usd"] for x in b.ledger if x["closed"]<HALF),6)
            two = round(t["net"]-one,6)
            rows.append(dict(model=name,draw=rep,regime=REGIMES[k],cost=cost,net=t["net"],
                         first_net=one,second_net=two,trades=t["trades"],dd_pct=t["dd_pct"]))
    return rows,dict(draw=rep,regime=REGIMES[k],sha256=sim.fingerprint(m),
                    blocks=" ".join(map(str,draw[-1][::5])))


def rank(history,simulated):
    groups = defaultdict(list)
    for r in simulated:
        groups[r["model"],r["regime"],r["cost"]].append(r)
    table = []
    for name,rule in RULES.items():
        if not rule:
            continue
        hist = [r for r in history if r["model"]==name]
        require(len(hist)==12,"History")
        med,active = {},0
        both = defaultdict(int)
        for regime in REGIMES:
            for cost in sim.COSTS:
                g = groups[name,regime,cost]
                require(len(g)==len(set(t["draw"]for t in g))==N,"Development coverage")
                med[regime,cost] = median(r["net"] for r in g)
                active += sum(r["trades"]>0 for r in g)
                both[cost] += sum(min(t["first_net"],t["second_net"])>0 for t in g)
        low = min(t["trades"]for t in hist if t["cost"]=="base")
        wins = sum(t["net"]>0 for t in hist)
        eligible = low>=15 and wins>=8 and active>=.8*len(REGIMES)*N*len(sim.COSTS)
        count = sum(all(med[k,c]>0 for c in sim.COSTS) for k in REGIMES)
        table.append(dict(model=name,**asdict(rule),eligible=eligible,min_trades=low,
                  profitable=wins,active=active,regimes=count,points=count+wins,both_base=both["base"],
                  both_stress=both["stress"],min_both=min(both.values()),worst=min(med.values()),
                  score=median(r["score"]for r in hist)))
    table.sort(key=lambda r:(not r["eligible"],-r["points"],-r["min_both"],-r["score"],-r["worst"],r["model"]))
    for i,r in enumerate(table):
        r["selected"] = i==0
    return table


if __name__=="__main__":
    jobs = [(i,k)for i in range(FIRST,FIRST+N)for k in range(len(REGIMES))]
    with ProcessPoolExecutor(8,initializer=init) as pool:
        history = [t for part in pool.map(fit,[tuple(RULES)[i::6] for i in range(6)])for t in part]
        print(len(history),"development accounts",flush=True)
        simulated,draws = [],[]
        for i,(rows,d) in enumerate(pool.map(training,jobs),1):
            simulated.extend(rows)
            draws.append(d)
            if i%48==0:
                print(i,"training paths",flush=True)
    require(len(history)==228 and len(simulated)==7296 and len({d["sha256"]for d in draws})==192,
            "Missing runs")
    table = rank(history,simulated)
    if (DOC/"selection.csv").exists():
        require(read("selection")==[{k:("" if v is None else str(v))for k,v in t.items()}for t in table],
                "Frozen selection changed")
    save("development",history)
    save("early-draws",draws)
    save("early-paths",simulated)
    save("selection",table)
    print("Selected",table[0])
