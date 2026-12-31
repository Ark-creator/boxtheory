"""Exploratory time-of-day study. Drop proposals, never close a live position at the cutoff."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_levelentry as entry
from m1_levelentry import DOC as STUDY, require

BLOCKS = ("09-12","12-15","15-19")
MODELS = ("E03Q","UE48")
DOC = STUDY/"hours"


def save(name,rows):
    DOC.mkdir(exist_ok=True)
    entry.j.f.pace.save(name,rows,DOC)


def restrict(data,skip):
    """Leave existing order management, candle state and trading costs intact."""
    require(skip in BLOCKS, "Unknown block")
    m,group = data
    args,plans,meta = group["U04"]
    selected = {i:p for i,p in plans.items() if meta[int(m["time"][i])].levels.session!=skip}
    return m,{"U04":(args,selected,meta)}


def replay_path(row):
    import m1_levelentry_markets as q
    src = q.sim.SOURCE
    rep = int(row["draw"])
    plan = q.draw(src,rep) if row["design"]=="long" else src.draw(rep)
    m,_ = q.market(src,plan,rep,q.REGIMES.index(row["regime"]))
    require(q.sim.fingerprint(m)==row["sha256"],"Price path differs from main study")
    data = entry.prepare(q.engine(src.frames(m),q.END))
    results = []
    for block in BLOCKS:
        part = restrict(data,block)
        for model in MODELS:
            for cost in q.sim.COSTS:
                t,_,tr = q.paths.replay(part,"P35",cost,runner=entry.run,model=model,book_type=q.Watched)
                require(not any(x["session"]==block for x in tr), "Off-hours fill")
                results.append(dict(sha256=row["sha256"],regime=row["regime"],
                                    model=model,skip=block,**t))
    return results


def compare():
    from concurrent.futures import ProcessPoolExecutor
    from statistics import median
    from m1_levelentry_markets import sim,long_init
    from m1_levelentry_history import periods
    sim.init()
    history = []
    for phase,data,a,z in periods():
        for block in BLOCKS:
            selected = restrict(data,block)
            for name in MODELS:
                for cost,opts in sim.COSTS.items():
                    r,b = entry.run(*selected,name+"-P35",a,z,**opts)
                    require(not any(t["session"]==block for t in b.ledger),"Off-hours fill")
                    history.append(dict(phase=phase,skip=block,cost=cost,**r))
    save("history",history)
    print("Replayed 48 historical accounts",flush=True)
    paths = entry.read("prices")
    rows = []
    for design,init in (("short",sim.init),("long",long_init)):
        subset = [p for p in paths if p["design"]==design]
        with ProcessPoolExecutor(5,initializer=init) as pool:
            for i,r in enumerate(pool.map(replay_path,subset),1):
                rows.extend(r)
                if i%96==0:
                    print(design,i,flush=True)
    require(len(rows)==6912,"Missing replays")
    save("results",rows)
    ref = {(r["model"],r["sha256"],r["cost"]):float(r["net"]) for r in entry.read("results")}
    out = []
    for name in MODELS:
        for block in BLOCKS:
            a,b = [[t for t in rows if t["model"]==name and t["skip"]==block and t["cost"]==cost]
                   for cost in ("base","stress")]
            require(len(a)==len(b)==576 and len({t["sha256"] for t in a})==576 and
                    all(x["sha256"]==y["sha256"] for x,y in zip(a,b)),"Unpaired path")
            better = sum(all(t["net"]>ref[name,t["sha256"],t["cost"]] for t in pair) for pair in zip(a,b))
            out.append(dict(model=name,skip=block,paths=len(a),both_costs=sum(min(x["net"],y["net"])>0
                            for x,y in zip(a,b)),positive=sum(t["net"]>0 for t in a),
                            median=round(median(t["net"] for t in a),6),
                            high_median=round(median(t["net"] for t in b),6),
                            worst_dd=max(t["dd_pct"] for t in a+b),
                            max_flat=max(t["peak_flat"] for t in a+b),ahead_parent_both=better))
    save("summary",out)
    print("Verified 576 hashes and 6,912 paired replays",flush=True)


if __name__=="__main__":
    compare()
