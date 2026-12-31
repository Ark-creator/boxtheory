"""Additional sizing checks, kept outside the original model selection."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import median
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18size import j,Book,ceiling,chosen,RULES,run,stamp,require,read,save,DAY,EPS,prepare
from m1_j18size_markets import sim,paths,market,draw,REGIMES,engine,END,SECOND,long_init
from m1_u04blend_history import periods,np
from m1_u04blend_gaps import gap,summarize
import m1_u04blend_quotes as q

BASE = replace(RULES["R03"],brake=100)


def gain_limit(basis):
    return 4.+min(8.,25.*max(0.,basis-1000.)/basis) if basis>0 else 4.


class Removal(Book):
    gains = False
    def permitted(self,minute,side,cost,basis):
        high = gain_limit(basis) if self.gains else 12.
        return ceiling(BASE,high,self.info[minute],side,cost,basis,self.closed_peak)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        proposed = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis<=0:
            return 0.
        cap = self.permitted(minute,side,spread+2*self.slip+self.fee,basis)
        units = max(0.,cap*basis/ask-sum(x.lots for x in positions))
        risk = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(proposed,100*units*risk/basis)

    def annotate(self,minute,p,positions):
        super().annotate(minute,p,positions)
        p.ceiling = self.permitted(minute,p.side,p.entry_spread+2*self.slip+self.fee,p.basis)
        require(p.gross<=p.ceiling+EPS and self.rule is None and self.limit==12.,"Scope")
        if self.gains:
            require(.02*max(0.,p.gross-4.)*p.basis<=.5*max(0.,p.basis-1000.)+.00001,
                    "Extra exposure above gains budget")


class Profit(Removal):
    gains = True


class ObservedD(gap.Observe,Removal):
    pass


class ObservedE(gap.Observe,Profit):
    pass


class MonitoredD(paths.Monitored,Removal):
    pass


class MonitoredE(paths.Monitored,Profit):
    pass


def simulate(row):
    rep,k = int(row["draw"]),REGIMES.index(row["regime"])
    src = sim.SOURCE
    plan = draw(src,rep) if rep>=SECOND else src.draw(rep)
    m,_ = market(src,plan,rep,k)
    require(sim.fingerprint(m)==row["sha256"],"Different prices")
    data = prepare(engine(src.frames(m),END))
    out = []
    for cost in sim.COSTS:
        for label,kind in (("D12",MonitoredD),("E12",MonitoredE)):
            t,_,tr = paths.replay(data,"P35",cost,runner=run,model="F120",book_type=kind)
            require(not t["stopout"] and t["gross_max"]<=12.000001,"Margin")
            out.append(dict(design=row["design"],draw=rep,regime=REGIMES[k],rule=label,**t))
    return out


def replays():
    sim.init()
    rows,jumps = [],[]
    def evaluate(sample,cost,identifier,data,a,z,opts):
        for label,kind in (("D12",Removal),("E12",Profit)):
            r,b = run(*data,"F120-P35",a,z,book_type=kind,**opts)
            if sample=="base" and cost=="base":
                r2,b2 = run(*data,"F120-P35",a,z,book_type=ObservedD if label=="D12" else ObservedE,**opts)
                require(b.ledger==b2.ledger and r==r2,"Observer mismatch")
                gap.verify(b2.ledger,b2.snapshots,b2.exit_index)
                for bp in (50,100,200):
                    jumps.append(summarize(label,bp,b2.snapshots.values(),len(b2.ledger))[0])
            rows.append(dict(sample=sample,cost=cost,id=identifier,rule=label,net=r["net"],
                           trades=r["trades"],dd_pct=r["dd_pct"],peak_flat=r["peak_flat"],
                           peak_gross=r["peak_gross"],above_four=r["above_four"]))
    for phase,data,a,z in periods():
        if phase=="stress":
            continue
        for cost,opts in sim.COSTS.items():
            evaluate(phase,cost,0,data,a,z,opts)
        if phase=="late":
            recent = data,a,z
    save("followup-gaps",jumps)
    raw = q.source()
    bars,clock = q.build(*raw,range(len(raw[2])),raw[2],q.TICK_START)
    data = prepare(engine(bars,q.FINAL))
    labels = {int(t):stamp(t)for t in data[0]["time"]}
    for cost,mode in (("base","main"),("stress","stress")):
        opts = dict(clock=clock,**q.settings(mode))
        evaluate("quotes",cost,0,data,q.TICK_START,q.FINAL,opts)
        for n,pairs in q.schedules(data[0]["time"]):
            evaluate("variable",cost,n,data,q.TICK_START,q.FINAL,
                     dict(**opts,schedule=q.Schedule(pairs,labels)))
    data,a,z = recent
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY)if a<=d*DAY<z]
    for left,right in zip(days,days[41:]):
        for cost,opts in sim.COSTS.items():
            evaluate("windows",cost,stamp(left)[:10],data,left,right+DAY,opts)
    require(len(rows)==612,"Missing accounts")
    save("followup-history",rows)
    return rows


def report(rows,synthetic):
    groups = defaultdict(list)
    for t in rows+synthetic:
        groups[t.get("design",t.get("sample")),t["cost"],t["rule"]].append(t)
    out = []
    for (sample,cost,rule),g in groups.items():
        net = [t["net"]for t in g]
        out.append(dict(sample=sample,cost=cost,rule=rule,runs=len(g),positive=sum(v>0 for v in net),
                 median=round(median(net),6),worst=min(net),best=max(net),
                 median_dd=round(median(t["dd_pct"]for t in g),6),worst_dd=max(t["dd_pct"]for t in g)))
    save("followup-summary",out)


if __name__=="__main__":
    require(chosen()==RULES["R03"],"Unexpected comparison")
    prices = read("prices")
    synthetic = []
    for design,init in (("short",sim.init),("long",long_init)):
        with ProcessPoolExecutor(6,initializer=init)as pool:
            jobs = pool.map(simulate,[t for t in prices if t["design"]==design])
            if design=="short":
                rows = replays()
                print("History and quotes",flush=True)
            for part in jobs:
                synthetic.extend(part)
        print(design,len(synthetic),flush=True)
    require(len(synthetic)==2304,"Missing comparisons")
    save("followup-results",synthetic)
    report(rows,synthetic)
