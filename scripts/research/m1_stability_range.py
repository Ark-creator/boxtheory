"""Exploratory December follow-up. Exclude or halve range trades on capped parents."""
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_stability as study
import m1_stability_history as history
from m1_robust_quotes import schedules, settings, Schedule
from m1_scenarios_quotes import source, build, save
from m1_lab import EXT_START, EXT_END, TICK_START, FINAL, JULY, engine, read, require, stamp

DOC = study.DOC/"range"
ANCHOR = study.f.DOC/"exits"
PARENTS = {"T01A":"T01A","U01B":"U01B","R1":"T01A","R2":"U01B","R3":"T01A","R4":"U01B"}


class RangeBook(study.EntryBook):
    def sizing(self,minute,*args):
        # The parent applies the 6x notional and risk limits before this adjustment.
        tier = super().sizing(minute,*args)
        return tier/2 if self.info[minute].regime=="range" else tier


def simulate(data,code,a,z,**opts):
    parent = PARENTS[code]
    bare,kw = study.options(parent)
    m,mapping = data
    args,plans,meta = mapping[bare]
    if code in ("R1","R2"):
        plans = {i:p for i,p in plans.items() if meta[int(m["time"][i])].regime!="range"}
    if code in ("R3","R4"):
        kw["book_type"] = RangeBook
    row,b = study.f.run(m,{bare:(args,plans,meta)},bare,a,z,**kw,**opts)
    group = [t for t in b.ledger if t["regime"]=="range"]
    require(not group or code not in ("R1","R2"),"Unexpected range fill")
    require(all(0<t["gross_at_order"]<=6+1.e-7 for t in b.ledger),"Notional cap")
    if code in ("R3","R4"):
        require(all(t["tier"]<=t["original_tier"]*.5+1.e-7 for t in group),"Range risk")
    if b.clock:
        fills = {q["minute"]:q for q in b.requests if q["status"]=="filled"}
        require(len(fills)==len(b.ledger) and all(
            (t["lots"],t["entry"],t["entry_ms"])==
            tuple(fills[stamp(t["opened"])][k] for k in ("lots","fill","arrival_ms"))
            for t in b.ledger),"Quote mismatch")
    return dict(row,code=code,parent=parent,range_trades=len(group),
                range_net=round(sum(t["usd"] for t in group),6)),b.ledger


def compare(data,phase,a,z,sample=0,ledger=None,**opts):
    rows = []
    for code,parent in PARENTS.items():
        row,tr = simulate(data,code,a,z,**opts)
        baseline = next((t for t in rows if t["code"]==parent),row)
        dn = round(row["net"]-baseline["net"],6)
        dd = round(row["dd_pct"]-baseline["dd_pct"],6)
        rows.append(dict(phase=phase,sample=sample,**row,net_change=dn,dd_change_pp=dd,
                         joint=dn>0 and dd<0))
        if ledger is not None:
            ledger.extend(dict(phase=phase,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                               side=t["side"],period=t["period"],regime=t["regime"],lots=t["lots"],
                               gross_at_order=t["gross_at_order"],tier=t["tier"],usd=t["usd"]) for t in tr)
    return rows


def validate(rows,draws):
    refs = {}
    for name in ("development","recheck"):
        for r in read(name,ANCHOR):
            if r.get("cost","1")=="1":
                refs[r["code"],r["phase"],0] = r
    for name in ("delay","additional-delay"):
        for r in read(name,ANCHOR):
            refs[r["code"],"jitter",int(r["sample"])] = r
    checked = 0
    for r in rows+draws:
        if r["code"]==r["parent"]:
            ref = refs[r["code"],r["phase"],r["sample"]]
            require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                        ("net","trades","dd_pct","buys","sells","sessions")),"Changed control")
            checked += 1
    require(checked==144 and len(rows)==48 and len(draws)==384,"Incomplete sample")


def main():
    old = history.older()
    ledger = []
    rows = compare(old,"older",history.past.START,history.past.END,ledger=ledger)
    bars = history.sim.Source().bars
    early = study.prepare(engine(bars,JULY))
    rows.extend(compare(early,"early",EXT_START,JULY,ledger=ledger))
    full = study.prepare(engine(bars,EXT_END))
    for name,start,opts in (("base",EXT_START,{}),("late",JULY,{}),
                            ("combined",EXT_START,dict(spread=.32,cost=2))):
        rows.extend(compare(full,name,start,EXT_END,ledger=ledger,**opts))
    m,quotes,days = source()
    candles,clock = build(m,quotes,days,range(len(days)),days,TICK_START)
    data = study.prepare(engine(candles,FINAL))
    for name in ("fast","main","slow"):
        rows.extend(compare(data,name,TICK_START,FINAL,ledger=ledger,clock=clock,**settings(name)))
    for row in rows:
        print(row["phase"],row["code"],row["net"],row["dd_pct"],row["trades"],flush=True)
    draws = []
    labels = {int(t):stamp(t) for t in data[0]["time"]}
    for n,pairs in schedules(data[0]["time"]):
        draws.extend(compare(data,"jitter",TICK_START,FINAL,n,clock=clock,
                             schedule=Schedule(pairs,labels),**settings("main")))
    validate(rows,draws)
    summary = []
    for code in PARENTS:
        group = [r for r in draws if r["code"]==code]
        net = [r["net"] for r in group]
        summary.append(dict(code=code,parent=PARENTS[code],draws=len(group),
                            positive=sum(v>0 for v in net),worst=min(net),best=max(net),
                            median=round(median(net),6),worst_dd=max(t["dd_pct"] for t in group),
                            ahead=sum(r["net_change"]>0 for r in group),
                            lower_dd=sum(r["dd_change_pp"]<0 for r in group),
                            joint=sum(r["joint"] for r in group)))
        print(summary[-1],flush=True)
    for name,table in (("runs",rows),("trades",ledger),("delay",draws),("summary",summary)):
        save(name,table,DOC)


if __name__=="__main__":
    main()
