"""Compare the frozen version and the original U04 on unseen paired price draws."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04adaptive import prepare,Book,TIERS,chosen,run,require,save,read
import m1_u04future as paths
from m1_u04future import np,sim,market,REGIMES,N,START,END,HALF,engine
from m1_u04future_results import summarize,both

FIRST = 281000


class Guarded(paths.Monitored,Book):
    pass


def play(job):
    rep,k,model = job
    src = sim.SOURCE
    draw = src.draw(rep)
    m,changes = market(src,draw,rep,k)
    tag = dict(path=(rep-FIRST)*len(REGIMES)+k+1,draw=rep,regime=REGIMES[k])
    gold = round(float(m["close"][-1]/src.last-1)*100,6)
    st = engine(src.frames(m),END)
    require(len(st.f.i)==42*600,"Missing decisions")
    data = prepare(st)
    if rep==FIRST:
        short = prepare(engine(src.frames(m[m["time"]<HALF]),HALF))
    rows = []
    for cost in sim.COSTS:
        for p in TIERS:
            for name in ("U04",model):
                code = name+"-"+p
                row,curve,tr = paths.replay(data,p,cost,runner=run,model=name,book_type=Guarded)
                if rep==FIRST and (not row["stopout"] or row["stop_session"]>21):
                    s,b = run(*short,code,START,HALF,**sim.COSTS[cost])
                    require(b.ledger==[t for t in tr if t["opened"]<HALF] and
                            abs(s["balance"]-curve[20])<1e-5,"Prefix changed")
                rows.append(dict(**tag,model=name,code=code,gold_pct=gold,**row))
    return rows,dict(**tag,sha256=sim.fingerprint(m),blocks=" ".join(map(str,draw[5][::5])),shocks=changes)


def evaluate(rows,model):
    groups = defaultdict(dict)
    for t in rows:
        for reg in ("All",t["regime"]):
            group = groups[t["code"],t["cost"],reg]
            require(t["path"] not in group,"Duplicate account")
            group[t["path"]] = t
    table,paired = [],[]
    for regime in ("All",*REGIMES):
        for cost in sim.COSTS:
            for p in TIERS:
                old = groups["U04-"+p,cost,regime]
                new = groups[model+"-"+p,cost,regime]
                require(old.keys()==new.keys(),"Missing matched prices")
                for name,current in (("U04",old),(model,new)):
                    table.append(dict(code=name+"-"+p,model=name,
                                **summarize(list(current.values()),regime,p,cost)))
                net = [new[i]["net"]-old[i]["net"] for i in old]
                dd = [new[i]["dd_pct"]-old[i]["dd_pct"] for i in old]
                paired.append(dict(regime=regime,cost=cost,profile=p,runs=len(net),
                    higher_net=sum(x>0 for x in net),lower_dd=sum(x<0 for x in dd),
                    joint=sum(x>0 and y<0 for x,y in zip(net,dd)),
                    median_net_change=round(median(net),6),median_dd_change=round(median(dd),6),
                    new_both_only=sum(both(new[i])and not both(old[i]) for i in old),
                    old_both_only=sum(both(old[i])and not both(new[i]) for i in old)))
    save("summary",table)
    save("paired",paired)


def control(model):
    refs = {(r["profile"],r["cost"]):r for r in paths.read("results") if r["path"]=="1"}
    sim.init()
    baseline,mark = play((paths.FIRST,0,model))
    for r in baseline:
        if r["model"]=="U04":
            old=refs.pop((r["profile"],r["cost"]))
            require(all(r[k]==float(old[k]) for k in ("net","dd_pct","trades","peak_flat")),"Control")
    require(not refs,"Missing prior control")


def main():
    model = chosen()
    control(model)
    jobs = [(i,k,model)for i in range(FIRST,FIRST+N)for k in range(len(REGIMES))]
    rows,draws = [],[]
    with ProcessPoolExecutor(8,initializer=sim.init)as pool:
        for n,(part,d) in enumerate(pool.map(play,jobs),1):
            rows.extend(part)
            draws.append(d)
            if n%96==0 or n==12:
                print(n,"paths",flush=True)
    prior = {r["sha256"]for key in ("draws","followup")for r in paths.read(key)}
    hashes = {d["sha256"]for d in draws}
    require(len(hashes)==len(jobs) and not hashes.intersection(prior) and len(rows)==len(jobs)*12,
            "Price draws")
    save("draws",draws)
    save("results",rows)
    evaluate(rows,model)
    print(len(rows),"accounts with",sum(t["stopout"]for t in rows),"margin failures",flush=True)


if __name__=="__main__":
    main()
