"""Post-selection attribution. Switch each of K03's two changes off in turn."""
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard import Book,opposition,prepare,chosen,read,save,run,require,stamp,DAY,EPS,j,Rule
from m1_j18guard_markets import sim,paths,market,draw,REGIMES,engine,END,FIRST,SECOND,long_init
from m1_u04blend_history import periods,np
import m1_u04blend_quotes as q


class CostOnly(Book):
    def __init__(self,code,*args,**opts):
        super().__init__(code,*args,**opts)
        self.guard = Rule(2.,"off",False)


class ConflictOnly(Book):
    def entry_guard(self,minute,plan,bid,ask):
        if opposition(self.info[minute],plan.side)>=2:
            return "confirmation"
        return super().entry_guard(minute,plan,bid,ask)


class CostMonitored(paths.Monitored,CostOnly):
    pass


class ConflictMonitored(paths.Monitored,ConflictOnly):
    pass


TESTS = (("cost_only",CostMonitored),("direction_only",ConflictMonitored))


def simulate(row):
    rep,k = int(row["draw"]),REGIMES.index(row["regime"])
    src = sim.SOURCE
    plan = draw(src,rep) if rep>=SECOND else src.draw(rep)
    m,_ = market(src,plan,rep,k)
    require(sim.fingerprint(m)==row["sha256"],"Changed prices")
    data = prepare(engine(src.frames(m),END))
    out = []
    for cost in sim.COSTS:
        for label,kind in TESTS:
            t,_,tr = paths.replay(data,"P35",cost,runner=run,model="J18",book_type=kind)
            require(not t["stopout"] and t["gross_max"]<=4.000001,"Risk")
            out.append(dict(design=row["design"],draw=rep,regime=REGIMES[k],rule=label,**t))
    return out


def real_replay():
    sim.init()
    rows = []
    def evaluate(tag,data,a,z,opts):
        for label,kind in TESTS:
            r,b = run(*data,"J18-P35",a,z,book_type=kind,**opts)
            require(all(t["factor"]==1 and opposition(b.info[t["opened"]],t["side"])<2
                        for t in b.ledger) if label=="direction_only" else
                    all(t["entry_atr"]+EPS>=1.5*(t["friction"]/t["lots"])
                        for t in b.ledger) if "clock" not in opts else True,"Invalid diagnostic order")
            rows.append(dict(**tag,rule=label,net=r["net"],trades=r["trades"],dd_pct=r["dd_pct"],
                             risk=r["peak_risk"],peak_gross=r["peak_gross"],discounted=r["discounted"]))
    for phase,data,a,z in periods():
        if phase=="stress":
            continue
        for cost,opts in sim.COSTS.items():
            evaluate(dict(sample=phase,cost=cost,id=0),data,a,z,opts)
        if phase=="late":
            recent = data,a,z
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = prepare(engine(bars,q.FINAL))
    labels = {int(t):stamp(t) for t in data[0]["time"]}
    for cost,mode in (("base","main"),("stress","stress")):
        opts = dict(clock=clock,**q.settings(mode))
        evaluate(dict(sample="quotes",cost=cost,id=0),data,q.TICK_START,q.FINAL,opts)
        for n,pairs in q.schedules(data[0]["time"]):
            evaluate(dict(sample="variable",cost=cost,id=n),data,q.TICK_START,q.FINAL,
                     dict(**opts,schedule=q.Schedule(pairs,labels)))
    data,a,z = recent
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY)if a<=d*DAY<z]
    for left,right in zip(days,days[41:]):
        for cost,opts in sim.COSTS.items():
            evaluate(dict(sample="windows",cost=cost,id=stamp(left)[:10]),data,left,right+DAY,opts)
    require(len(rows)==612,"Incomplete controls")
    save("diagnostic-history",rows)
    return rows


def summarize(rows,synthetic):
    groups = defaultdict(list)
    for t in rows+synthetic:
        sample = t.get("design",t.get("sample"))
        groups[sample,t["cost"],t["rule"]].append(t)
    out = []
    for (sample,cost,rule),g in groups.items():
        net = [t["net"]for t in g]
        out.append(dict(sample=sample,cost=cost,rule=rule,runs=len(g),
                 positive=sum(v>0 for v in net),median=round(median(net),6),
                 worst=min(net),best=max(net),median_dd=round(median(t["dd_pct"]for t in g),6),
                 worst_dd=max(t["dd_pct"]for t in g)))
    save("diagnostic-summary",out)


if __name__=="__main__":
    require(chosen()=="K03","Diagnostics for K03 only")
    prices = read("prices")
    synthetic = []
    for design,init in (("short",sim.init),("long",long_init)):
        with ProcessPoolExecutor(6,initializer=init)as pool:
            jobs = pool.map(simulate,[t for t in prices if t["design"]==design])
            if design=="short":
                rows = real_replay()
                print("History and quotes",flush=True)
            for part in jobs:
                synthetic.extend(part)
        print(design,len(synthetic),flush=True)
    require(len(synthetic)==2304,"Missing comparisons")
    save("diagnostic-results",synthetic)
    summarize(rows,synthetic)
