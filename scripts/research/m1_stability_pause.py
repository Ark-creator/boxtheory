"""Paired two-by-two test of daily profit pauses and volatility-sensitive sizing."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_scenarios as sim
import m1_stability as study
from m1_stability import prepare,EntryBook,require,stamp,DAY,f
from m1_stability_history import older,engine,EXT_START,EXT_END,JULY,past
from m1_stability_quotes import q,tape
from m1_short_months import calendar
from m1_frontier import pace,old,prior

DOC = study.DOC/"pause"
CASES = ("T01A","J12","F1","F2")
REFS = {"F1":"T01A","F2":"J12","J12":"T01A","T01A":"T01A"}


def save(name,rows):
    pace.save(name,rows,DOC)


class Earlier(EntryBook):
    def finish(self,minute,event):
        super().finish(minute,event)
        if not self.active and self.balance>=self.opening*1.0025-1e-8:
            self.day_pause = True


def run(archive,c,start,end,**opts):
    bare,kw = study.options(REFS[c] if c.startswith("F") else c)
    if c.startswith("F"):
        kw["book_type"] = Earlier
    r,b = f.run(*archive,bare,start,end,**kw,**opts)
    require(all(t["gross_at_order"]<=6+1e-7 for t in b.ledger),"Gross cap")
    if b.clock:
        by = {r["minute"]:r for r in b.requests if r["status"]=="filled"}
        require(len(by)==len(b.ledger) and all(
            (t["lots"],t["entry"],t["entry_ms"])==(by[stamp(t["opened"])]["lots"],
             by[stamp(t["opened"])]["fill"],by[stamp(t["opened"])]["arrival_ms"])
            for t in b.ledger),"Fill drift")
    return dict(r,code=c,parent=REFS[c]),b


def verify(rows,base,keys):
    ref = {tuple(str(t[k]) for k in keys):t for t in base}
    for t in rows:
        if t["code"] in CASES[:2]:
            r = ref[tuple(str(t[k]) for k in keys)]
            require(all(float(r[k])==t[k] for k in ("net","dd_pct","trades")),"Parent drift")


def score():
    full = prepare(engine(sim.Source().bars,EXT_END))
    history,trades = [],[]
    for phase,data,start,end,opts in (("older",older(),past.START,past.END,{}),
            ("late",full,JULY,EXT_END,{}),("base",full,EXT_START,EXT_END,{}),
            ("stress",full,EXT_START,EXT_END,sim.COSTS["stress"])):
        for c in CASES:
            r,b = run(data,c,start,end,**opts)
            history.append(dict(phase=phase,**r))
            if phase=="base":
                trades.extend(dict(code=c,**dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))
                              for t in b.ledger)
    verify(history,study.read("history"),("phase","code"))
    save("history",history)
    save("trades",trades)
    data,clock,days = tape()
    fixed,rows = [],[]
    def replay(c,**opts):
        return run(data,c,q.TICK_START,q.FINAL,clock=clock,**opts)[0]
    for c in CASES:
        for key in q.prior.SETTINGS:
            fixed.append(dict(phase=key,**replay(c,**q.prior.settings(key))))
        for d in days:
            rows.append(dict(test="omit",sample=stamp(d)[:10],
                         **replay(c,omit=(d//DAY,),**q.prior.settings("main"))))
    verify(fixed,study.read("quotes"),("phase","code"))
    save("quotes",fixed)
    labels = {int(t):stamp(t) for t in data[0]["time"]}
    for draw,pairs in q.prior.schedules(data[0]["time"]):
        schedule = q.prior.Schedule(pairs,labels)
        for name,extra in (("jitter",0),("extra",150)):
            for c in CASES:
                rows.append(dict(test=name,sample=draw,
                    **replay(c,pre=150,wire=250,extra=extra,cost=1,schedule=schedule)))
    verify(rows,study.read("timing"),("test","code","sample"))
    save("timing",rows)
    print("History and quote accounts",len(history)+len(rows)+len(fixed),flush=True)


def window_group(chunk):
    global DATA
    if "DATA" not in globals():
        DATA = prepare(engine(sim.SOURCE.bars,EXT_END))
    return [dict(test=test,start=date,end_exclusive=stop,**run(DATA,c,a,z,**opts)[0])
            for n,date,stop,a,z in chunk for c in CASES
            for test,opts in (("two",{}),("costs",sim.COSTS["stress"]))]


def windows():
    days = np.unique(sim.Source().bars["M1"]["time"]//DAY).tolist()
    periods = [p for p in calendar(days,"L21") if p[0]==2]
    with ProcessPoolExecutor(max_workers=6,initializer=sim.init) as pool:
        rows = [r for sub in pool.map(window_group,[periods[i:i+6] for i in range(0,len(periods),6)]) for r in sub]
    data = older()
    days = np.unique(data[0]["time"]//DAY).tolist()
    for d,z in zip(days,days[41:]):
        rows.extend(dict(test="older",start=stamp(d*DAY)[:10],end_exclusive=stamp((z+1)*DAY)[:10],
                         **run(data,c,d*DAY,(z+1)*DAY)[0]) for c in CASES)
    verify(rows,study.read("windows"),("test","code","start"))
    save("windows",rows)
    print("Calendar accounts",len(rows),flush=True)


def sample(job):
    rep,regime = job
    src = sim.SOURCE
    raw = sim.prices(src,src.draw(rep),rep,regime)
    end = int((sim.DAYS[-1]+1)*DAY)
    data = prepare(engine(src.frames(raw),end))
    rows = []
    for cost,opts in sim.COSTS.items():
        for c in CASES:
            r,b = run(data,c,sim.START,end,**opts)
            require(r["sessions"]==42,"Price length")
            rows.append(dict(test="sim42" if cost=="base" else "harsh42",replicate=rep,regime=regime,**r))
    return rows,dict(regime=regime,replicate=rep,sha256=sim.fingerprint(raw))


def markets():
    jobs = [(i,k) for i in range(224,256) for k in sim.REGIMES]
    rows,draws = [],[]
    with ProcessPoolExecutor(max_workers=9,initializer=sim.init) as pool:
        for g,x in pool.map(sample,jobs):
            rows.extend(g)
            draws.append(x)
    used = {r["sha256"] for d in (study.DOC,f.DOC,f.DOC/"exits",sim.DOC,prior.DOC,old.DOC)
            for r in pace.read("draws",d)}
    new = {r["sha256"] for r in draws}
    require(not (used & new) and len(new)==len(jobs),"Market reused")
    save("scenarios",rows)
    save("draws",draws)
    print("Price accounts",len(rows),flush=True)


def summary():
    groups = {}
    for k,keys in (("windows",("start",)),("timing",("sample",)),("scenarios",("regime","replicate"))):
        for t in pace.read(k,DOC):
            paired = groups.setdefault((t["test"],t["code"]),{})
            ix = tuple(t[key] for key in keys)
            require(ix not in paired,"Duplicate")
            paired[ix] = t
    table = []
    for test,n in dict(two=189,costs=189,older=39,jitter=64,extra=64,omit=15,sim42=256,harsh42=256).items():
        for c in CASES:
            g = groups[test,c]
            require(len(g)==n,"Test size")
            net = [float(t["net"]) for t in g.values()]
            row = dict(code=c,test=test,runs=len(g),profitable=sum(x>0 for x in net),
                       median=round(median(net),6),worst=min(net),best=max(net),
                       max_dd=max(float(t["dd_pct"]) for t in g.values()),
                       touched=sum(int(t["first_hit_day"])>0 for t in g.values()),
                       finished=sum(x>=3000 for x in net))
            for control in CASES[:2]:
                by = groups[test,control]
                delta = [float(r["net"])-float(by[j]["net"]) for j,r in g.items()]
                dd = [float(r["dd_pct"])-float(by[j]["dd_pct"]) for j,r in g.items()]
                row["joint_"+control] = sum(x>0 and y<0 for x,y in zip(delta,dd))
                row["median_change_"+control] = round(median(delta),6)
            table.append(row)
    save("summary",table)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    jobs = dict(score=score,windows=windows,markets=markets,summary=summary)
    parser.add_argument("job",choices=jobs)
    jobs[parser.parse_args().job]()
