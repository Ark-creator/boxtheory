"""Matched archival replays, restarts, and single-rule removal checks."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_swingentry import prior,base,prepare,chosen,panel,run,save,read,require,stamp,DAY
from m1_swingentry_fit import inputs,sim,engine,JULY,EXT_START,np
from m1_lab import EXT_END


def periods():
    old,early = inputs()
    full = prepare(engine(sim.SOURCE.bars,EXT_END))
    return (old,early,("late",full,JULY,EXT_END),("base",full,EXT_START,EXT_END),
            ("stress",full,EXT_START,EXT_END))


def continuous(codes):
    out,trades,moves = [],[],[]
    for phase,data,a,z in periods():
        opts = sim.COSTS["stress" if phase=="stress" else "base"]
        for code in codes:
            r,b = run(*data,code,a,z,**opts)
            require(r["sessions"]==dict(older=80,early=106,late=125,base=231,stress=231)[phase],"Calendar")
            out.append(dict(phase=phase,**r))
            if phase=="base" and not (code.startswith("W") and "D" in code):
                trades.extend(dict(code=code,**dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))
                              for t in b.ledger)
                moves.extend(dict(code=code,**t) for t in b.moves)
    return out,trades,moves


def history():
    sim.init()
    model = chosen()
    codes = panel()
    removed = tuple(model+"D"+str(i)+"-P35" for i in range(1,5))
    all_rows,trades,stops = continuous(codes+removed)
    rows = [r for r in all_rows if r["code"] in codes]
    refs = {(r["phase"],r["code"]):r for r in prior.read("history")+prior.read("removals")}
    dev = {(r["phase"],r["code"]):r for r in read("development") if r["cost"]=="base"}
    for r in rows:
        if r["phase"] in ("early","older"):
            ref = dev[r["phase"],r["code"]]
        elif (r["phase"],r["code"]) in refs:
            ref = refs[r["phase"],r["code"]]
        else:
            continue
        require(all(r[k]==float(ref[k])for k in ("net","trades","buys","sells","dd_pct")),"Archive mismatch")
    require(len(trades)==sum(r["trades"] for r in rows if r["phase"]=="base") and
            len(stops)==sum(r["trail_updates"] for r in rows if r["phase"]=="base"),"Ledger")
    save("history",rows)
    save("trades",trades)
    save("stops",stops)
    save("removals",[r for r in all_rows if r["code"] in removed or r["code"]==model+"-P35"])
    print(len(all_rows),"accounts",len(trades),"trades",len(stops),"stop updates",flush=True)


def rolls(phase):
    codes = panel()
    name,data,a,z = next(t for t in periods() if t[0]==phase)
    days = np.unique(data[0]["time"]//DAY).tolist()
    days = [d for d in days if a<=d*DAY<z]
    out = []
    for i,(start,stop) in enumerate(zip(days,days[41:])):
        for code in codes:
            for cost,opts in sim.COSTS.items():
                r,_ = run(*data,code,start*DAY,(stop+1)*DAY,**opts)
                require(r["sessions"]==42,"Window length")
                out.append(dict(phase=name,start=stamp(start*DAY)[:10],last=stamp(stop*DAY)[:10],
                        cost=cost,disjoint=i%42==0,**r))
    require(len(out)==dict(older=39,early=65,late=84)[name]*18,"Window count")
    return out


def windows():
    phases = ("older","early","late")
    with ProcessPoolExecutor(3,initializer=sim.init) as pool:
        rows = [t for group in pool.map(rolls,phases) for t in group]
    table = []
    for phase in phases:
        for cost in sim.COSTS:
            for c in panel():
                g = [r for r in rows if (r["phase"],r["code"],r["cost"])==(phase,c,cost)]
                net = [x["net"]for x in g]
                separate = [r for r in g if r["disjoint"]]
                table.append(dict(phase=phase,cost=cost,code=c,runs=len(g),profitable=sum(v>0 for v in net),
                        median=round(median(net),6),worst=min(net),best=max(net),max_dd=max(r["dd_pct"]for r in g),
                        separate=len(separate),separate_wins=sum(x["net"]>0 for x in separate)))
    save("windows",rows)
    save("window-summary",table)
    print(len(rows),"calendar restarts",flush=True)


if __name__=="__main__":
    {"history":history,"windows":windows}[sys.argv[1]]()
