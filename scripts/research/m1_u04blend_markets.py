"""Evaluate the frozen blend, U04, G15 and G15D4 on paired price paths."""
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import BENCH,breakdown,prepare,Book,TIERS,chosen,run,require,save,read
import m1_u04future as paths
from m1_u04future import np,sim,market,REGIMES,N,START,END,HALF,engine
from m1_u04future_results import summarize,both

FIRST = 321000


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
    rows,ablation = [],[]
    for cost in sim.COSTS:
        for p in TIERS:
            tests = (*BENCH,model)
            if p=="P35":
                tests += tuple(model+"D"+str(i) for i in range(1,5))
            for name in tests:
                code = name+"-"+p
                row,curve,tr = paths.replay(data,p,cost,runner=run,model=name,book_type=Guarded)
                if rep==FIRST and (not row["stopout"] or row["stop_session"]>21):
                    s,b = run(*short,code,START,HALF,**sim.COSTS[cost])
                    require(b.ledger==[t for t in tr if t["opened"]<HALF] and
                            abs(s["balance"]-curve[20])<1e-5,"Prefix changed")
                target = rows if name in tests[:4] else ablation
                target.append(dict(**tag,model=name,code=code,gold_pct=gold,**row,**breakdown(tr),discounted=sum(x["factor"]<1 for x in tr)))
    return rows,ablation,dict(**tag,sha256=sim.fingerprint(m),blocks=" ".join(map(str,draw[5][::5])),shocks=changes)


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
                for name in (*BENCH,model):
                    current = groups[name+"-"+p,cost,regime]
                    table.append(dict(code=name+"-"+p,model=name,
                                **summarize(list(current.values()),regime,p,cost)))
                for ref in BENCH:
                    old = groups[ref+"-"+p,cost,regime]
                    require(old.keys()==new.keys(),"Pairs")
                    net = [new[i]["net"]-old[i]["net"] for i in old]
                    dd = [new[i]["dd_pct"]-old[i]["dd_pct"] for i in old]
                    paired.append(dict(against=ref,regime=regime,cost=cost,profile=p,runs=len(net),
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
    baseline,_,mark = play((paths.FIRST,0,model))
    for r in baseline:
        if r["model"]=="U04":
            old=refs.pop((r["profile"],r["cost"]))
            require(all(r[k]==float(old[k]) for k in ("net","dd_pct","trades","peak_flat")),"Control")
    require(not refs,"Missing prior control")


def main():
    model = chosen()
    control(model)
    jobs = [(i,k,model)for i in range(FIRST,FIRST+N)for k in range(len(REGIMES))]
    rows,ablations,draws = [],[],[]
    with ProcessPoolExecutor(8,initializer=sim.init)as pool:
        for n,(part,diagnostic,d) in enumerate(pool.map(play,jobs),1):
            rows.extend(part)
            ablations.extend(diagnostic)
            draws.append(d)
            if n%96==0 or n==12:
                print(n,"paths",flush=True)
    prior = {r["sha256"]for key in ("draws","followup")for r in paths.read(key)}
    import m1_u04adaptive as v
    prior.update(r["sha256"] for r in v.read("draws"))
    import m1_hybrid as h
    import m1_swingentry as w
    prior.update(r["sha256"]for module in (h,w)for r in module.read("draws"))
    prior.update(r["sha256"]for r in read("early-draws"))
    import m1_u04shield as g
    prior.update(r["sha256"]for key in ("early-draws","draws","long-draws") for r in g.read(key))
    hashes = {d["sha256"]for d in draws}
    require(len(hashes)==len(jobs) and not hashes.intersection(prior) and len(rows)==len(jobs)*24 and len(ablations)==len(jobs)*8,
            "Price draws")
    save("draws",draws)
    save("results",rows)
    save("diagnostic",ablations)
    compare = []
    for j in range(1,5):
        code = model+"D"+str(j)+"-P35"
        for cost in sim.COSTS:
            selected = [r for r in ablations if r["code"]==code and r["cost"]==cost]
            compare.append(dict(code=code,**summarize(selected,"All","P35",cost)))
    save("diagnostic-summary",compare)
    evaluate(rows,model)
    print(len(rows),"accounts with",sum(t["stopout"]for t in rows),"margin failures",flush=True)


if __name__=="__main__":
    main()
