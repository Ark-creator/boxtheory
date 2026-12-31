"""Exploratory profit pauses and moving stops with 6x entry exposure."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean,median
import math
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_frontier_quotes as q
from m1_frontier import FrontierBook, pace, prepare, run, require, DAY, DOC, prior, old
from m1_frontier_history import fit_inputs, sim, EXT_START, EXT_END, JULY, engine
from m1_climate_paths import summarize
from m1_adaptive_rules import AdaptiveBook

DEST = DOC/"exits"
PARENTS = ("U01","T01")
RULES = ("","A","B","C","D","E","F")
CASES = tuple(c+r for c in PARENTS for r in RULES)
FIRST,COUNT = 160,32


def save(name,rows):
    pace.save(name,rows,DEST)


class Protected(FrontierBook):
    def __init__(self,code,*args,rule,**kw):
        super().__init__(code,*args,**kw)
        require(code in PARENTS and rule in RULES and self.limit==6,"Case mismatch")
        self.rule = rule
        self.trail = rule in ("C","D","E","F")

    def finish(self,minute,event):
        super().finish(minute,event)
        if self.rule in ("A","B") and not self.active:
            trigger = .005 if self.rule=="A" else .0075
            if self.balance>=self.opening*(1+trigger)-1e-8:
                self.day_pause = True

    def manage(self,minute,bid,ask):
        if self.rule=="F":
            return AdaptiveBook.manage(self,minute,bid,ask)
        if not self.trail or self.managed_at==minute:
            return
        self.managed_at = minute
        trigger = {"C":1.,"D":1.5,"E":2.}[self.rule]
        for p in self.active:
            s = p.side
            mark = bid if s==1 else ask
            if p.opened>=minute or s*(mark-p.entry)+1e-9<trigger*p.risk:
                continue
            stop = s*math.ceil(100*(s*p.entry+self.slip+self.fee)-1e-9)/100
            if s*(stop-p.stop)>1e-9 and min(s*(mark-stop),s*(p.target-mark))>=.20-1e-9:
                p.stop = stop
                self.trail_updates += 1


def options(code):
    return dict(book_type=Protected,rule=code[3:])


def record(code,pair):
    r,b = pair
    require(all(t["gross_at_order"]<=6+1.e-7 and
                (t["sl"]==t["original_sl"] or t["side"]*(t["sl"]-t["entry"])>=b.slip+b.fee-1e-8)
                for t in b.ledger),"Exposure or trailing violation")
    return dict(r,code=code,parent=code[:3],updates=b.trail_updates,trailed=b.trailing_exits)


def replay(data,code,start,end,**opts):
    return record(code,run(*data,code[:3],start,end,**options(code),**opts))


def fit(group):
    archive = fit_inputs()
    return [dict(phase=phase,cost=cost,**replay(data,c,a,b,cost=cost))
            for c in group for phase,data,a,b in archive for cost in (1,2)]


def select():
    with ProcessPoolExecutor(max_workers=5,initializer=sim.init) as pool:
        rows = [t for part in pool.map(fit,[CASES[i::5] for i in range(5)]) for t in part]
    refs = {(r["code"],r["phase"],r["cost"]):r for r in rows}
    require(len(rows)==len(refs)==56,"Development runs")
    ranks = []
    for code in CASES:
        if code in PARENTS:
            continue
        group = [t for t in rows if t["code"]==code]
        delta = []
        for t in group:
            b = refs[code[:3],t["phase"],t["cost"]]
            delta.append((t["net"]-b["net"])/10+b["dd_pct"]-t["dd_pct"])
        ok = all(t["net"]>0 and t["dd_pct"]<20 and t["trades"]>=40 for t in group)
        ranks.append(dict(code=code,parent=code[:3],eligible=ok,score=round(min(delta),8),
                          average=round(mean(delta),8),worst_dd=max(t["dd_pct"] for t in group)))
    chosen = min(ranks,key=lambda t:(not t["eligible"],-t["score"],-t["average"],t["worst_dd"],t["code"]))
    for t in ranks:
        t["selected"] = t is chosen
    save("development",rows)
    save("selection",ranks)
    print("Exploratory choice",chosen,flush=True)


def focus():
    code, = [r["code"] for r in pace.read("selection",DEST) if r["selected"]=="True"]
    return code[:3],code


def score():
    models = focus()
    archive = prepare(engine(sim.Source().bars,EXT_END))
    rows = [dict(phase=p,**replay(archive,c,a,EXT_END,**opts))
            for c in CASES for p,a,opts in (("base",EXT_START,{}),("late",JULY,{}),
                                            ("combined",EXT_START,sim.COSTS["stress"]))]
    m,quotes,days = q.source()
    candles,clock = q.build(m,quotes,days,range(len(days)),days,q.TICK_START)
    ctx = (*prepare(engine(candles,q.FINAL)),clock,days)
    for code in CASES:
        for setting in ("fast","main","slow"):
            pair = q.simulate(ctx,code[:3],**options(code),**q.prior.settings(setting))
            rows.append(dict(phase=setting,**record(code,pair)))
    anchors = {(t["code"],t["phase"]):t for t in pace.read("limits",DOC) if t["cap"]=="6"}
    for t in rows:
        if t["code"] in PARENTS:
            base = anchors["B02" if t["code"]=="U01" else "B18",t["phase"]]
            require(all(float(base[k])==t[k] for k in ("net","dd_pct","trades")),"Parent changed")
    save("recheck",rows)
    delays = timing(ctx,models)
    save("delay",delays)
    print("Exit checks",len(rows),len(delays),flush=True)


def timing(ctx,models):
    labels = {int(t):q.stamp(t) for t in ctx[0]["time"]}
    delays = []
    refs = {int(r["sample"]):r for r in pace.read("additional-delay",q.DOC)
            if r["code"]==models[0] and r["scenario"]=="jitter"}
    for draw,pairs in q.prior.schedules(ctx[0]["time"]):
        sched = q.prior.Schedule(pairs,labels)
        for code in models:
            pair = q.simulate(ctx,code[:3],**options(code),schedule=sched,**q.prior.settings("main"))
            r = record(code,pair)
            if code==models[0]:
                require(r["net"]==float(refs[draw]["net"]) and r["dd_pct"]==float(refs[draw]["dd_pct"]),
                        "Schedule drift")
            delays.append(dict(sample=draw,**r))
    return delays


def sample(job):
    rep,regime,codes = job
    src = sim.SOURCE
    m = sim.prices(src,src.draw(rep),rep,regime)
    end = int((sim.DAYS[-1]+1)*DAY)
    archive = prepare(engine(src.frames(m),end))
    rows = []
    for cost,opts in sim.COSTS.items():
        for code in codes:
            r = replay(archive,code,sim.START,end,**opts)
            require(r["sessions"]==42,"Market length")
            rows.append(dict(replicate=rep,regime=regime,cost=cost,**r))
    return rows,dict(regime=regime,replicate=rep,sha256=sim.fingerprint(m))


def markets(models=None,prefix=""):
    models = models or focus()
    jobs = [(i,k,models) for i in range(FIRST,FIRST+COUNT) for k in sim.REGIMES]
    rows,draws,total = [],[],[]
    with ProcessPoolExecutor(max_workers=10,initializer=sim.init) as pool:
        for g,f in pool.map(sample,jobs):
            rows.extend(g)
            draws.append(f)
    archived = {r["sha256"] for d in (sim.DOC,prior.DOC,old.DOC,DOC) for r in pace.read("draws",d)}
    new = {r["sha256"] for r in draws}
    require(not (archived & new) and len(new)==len(jobs),"Repeated market")
    for cost in sim.COSTS:
        for regime in ("All",*sim.REGIMES):
            pairs = [[r for r in rows if r["cost"]==cost and r["code"]==c and
                      (regime=="All" or r["regime"]==regime)] for c in models]
            require(len(pairs[0])==(len(jobs) if regime=="All" else COUNT),"Market count")
            for code,g in zip(models,pairs):
                paired = list(zip(g,pairs[models.index(code[:3])],strict=True))
                require(all((x["regime"],x["replicate"])==(y["regime"],y["replicate"]) for x,y in paired),
                        "Mispaired market")
                total.append(dict(code=code,regime=regime,cost=cost,paths=len(g),**summarize(g),
                          joint=sum(x["net"]>y["net"] and x["dd_pct"]<y["dd_pct"] for x,y in paired),
                          median_delta=round(median(x["net"]-y["net"] for x,y in paired),6)))
    if prefix:
        require([r["sha256"] for r in draws]==[r["sha256"] for r in pace.read("draws",DEST)],
                "Market change")
    save(prefix+"scenarios",rows)
    save(prefix+"summary",total)
    if not prefix:
        save("draws",draws)
    print("Additional markets",len(jobs),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = {"select":select,"score":score,"markets":markets}
    parser.add_argument("job",choices=tasks)
    tasks[parser.parse_args().job]()
