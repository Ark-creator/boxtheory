"""Post-selection follow-up. No tuning on the new 192 common prices."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import chosen,read,save,require,run,prepare,stamp,breakdown
from m1_u04blend_markets import Guarded,paths,sim,engine,REGIMES,market,END,HALF,START
from m1_u04blend_history import periods
import m1_u04blend_quotes as q

FIRST = 323000


def history(models,prefix="followup",candidate="J17"):
    sim.init()
    rows,ledger = [],[]
    old = {(r["phase"],r["code"]):r for r in read("removals")+read("history")}
    for phase,data,a,z in periods():
        for name in models:
            code = name+"-P35"
            r,b = run(*data,code,a,z,**sim.COSTS["stress" if phase=="stress" else "base"])
            if name!=candidate:
                require(all(str(r[k])==old[phase,code][k] for k in ("net","dd_pct","trades")),"History control")
            elif phase=="base":
                ledger.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]))for t in b.ledger)
            rows.append(dict(phase=phase,**r))
    save(prefix+"-history",rows)
    save(prefix+"-trades",ledger)


def quotes(models,prefix="followup",candidate="J17"):
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = prepare(q.engine(bars,q.FINAL))
    labels = {int(t):stamp(t)for t in data[0]["time"]}
    opts = q.settings("main")
    cases = [("main","",opts)]+[("jitter",str(n),dict(**opts,schedule=q.Schedule(pairs,labels)))
        for n,pairs in q.schedules(data[0]["time"])]
    refs = {(r["code"],r["scenario"],r["sample"]):r for r in read("diagnostic-quotes")}
    for r in read("quotes/fixed")+read("quotes/delay"):
        if r["model"]=="G15D4":
            refs[r["code"],r["scenario"],r["sample"]] = r
    rows = []
    for name in models:
        for mode,n,options in cases:
            tag = dict(scenario=mode,sample=n,code=name+"-P35")
            t,b = q.trial((data,clock),tag,q.TICK_START,q.FINAL,[],options)
            if name!=candidate:
                ref = refs[t["code"],mode,n]
                require(all(float(ref[k])==t[k] for k in ("net","dd_pct","trades")),"Timing control")
            if name==candidate and mode=="main":
                save(prefix+"-quote-trades",[dict(x,opened=stamp(x["opened"]),closed=stamp(x["closed"]))for x in b.ledger])
            rows.append(t)
    save(prefix+"-quotes",rows)


def evaluate(job):
    rep,k,models,first = job
    src = sim.SOURCE
    draw = src.draw(rep)
    m,_ = market(src,draw,rep,k)
    data = prepare(engine(src.frames(m),END))
    if rep==first:
        partial = prepare(engine(src.frames(m[m["time"]<HALF]),HALF))
    out = []
    for name in models:
        for cost in sim.COSTS:
            row,curve,tr = paths.replay(data,"P35",cost,runner=run,model=name,book_type=Guarded)
            require(not row["stopout"] and row["gross_max"]<=4.000001,"Capped account")
            if rep==first:
                s,b = run(*partial,name+"-P35",START,HALF,**sim.COSTS[cost])
                require(b.ledger==[t for t in tr if t["opened"]<HALF] and
                        abs(s["balance"]-curve[20])<1e-5,"Prefix changed")
            out.append(dict(draw=rep,regime=REGIMES[k],model=name,**row,**breakdown(tr)))
    return dict(draw=rep,regime=REGIMES[k],sha256=sim.fingerprint(m)),out


def main(exits=False):
    name = chosen()
    require(name=="J12","Frozen experiment")
    prefix,candidate,first = ("exits","J18",324000)if exits else ("followup","J17",FIRST)
    models = (name+"D1",name,"G15D4",candidate) if exits else (name+"D1",name,candidate)
    jobs = [(i,k,models,first)for i in range(first,first+16)for k in range(len(REGIMES))]
    draws,rows,table = [],[],[]
    with ProcessPoolExecutor(6 if exits else 4,initializer=sim.init)as pool:
        running = pool.map(evaluate,jobs)
        history(models,prefix,candidate)
        print("Historical replays complete",flush=True)
        quotes(models,prefix,candidate)
        print("Recorded quotes complete",flush=True)
        for item,result in running:
            rows.extend(result)
            draws.append(item)
    require(len(rows)==384*len(models) and len({d["sha256"]for d in draws})==192,"Sample")
    save(prefix+"-draws",draws)
    save(prefix+"-results",rows)
    for name in models:
        for cost in sim.COSTS:
            for regime in ("All",*REGIMES):
                g = [r for r in rows if r["model"]==name and r["cost"]==cost and regime in ("All",r["regime"])]
                net = [t["net"]for t in g]
                table.append(dict(model=name,cost=cost,regime=regime,runs=len(g),
                      profitable=sum(x>0 for x in net),inactive=sum(not x["trades"] for x in g),
                      both_positive=sum(min(x["first_net"],x["second_net"])>0 for x in g),
                      median=round(median(net),6),worst=min(net),best=max(net),
                      median_dd=round(median(x["dd_pct"]for x in g),6),max_dd=max(x["dd_pct"]for x in g)))
    save(prefix+"-summary",table)
    print(len(rows),"follow-up replays",flush=True)


if __name__=="__main__":
    main("--exits" in sys.argv)
