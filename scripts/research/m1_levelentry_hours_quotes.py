"""Post-hoc broker-hour omissions on 15 saved sessions, separate from LE01 to LE06."""
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend_quotes import offline
if __name__=="__main__":
    sys.addaudithook(offline)

import m1_levelentry as model
from m1_levelentry_hours import restrict, MODELS, BLOCKS, DOC, save
from m1_levelentry_quotes import (DOC as ARCHIVE, ALL, FIXED, engine, source, build, stamp, read,
                                 schedules, settings, Schedule, audit_context, check_flags, trial,
                                 require, FINAL, TICK_START)

PAIR = {"main":"stress","stress":"main","jitter":"jitter_stress","jitter_stress":"jitter"}


def summary(rows):
    index = {(t["model"],t["skip"],t["scenario"],t["sample"]):t for t in rows}
    require(len(index)==len(rows)==780,"Incomplete quote grid")
    out = []
    for name in MODELS:
        for skip in BLOCKS:
            for mode in ALL:
                tests = [t for t in rows if (t["model"],t["skip"],t["scenario"])==(name,skip,mode)]
                require(len(tests)==(1 if mode in FIXED else 64),"Unexpected schedule count")
                other = [index[name,skip,PAIR[mode],t["sample"]] for t in tests]
                def med(key):
                    return round(median(t[key] for t in tests),6)
                out.append(dict(model=name,skip=skip,scenario=mode,code=name+"-P35",runs=len(tests),
                    median=med("net"),worst=min(t["net"] for t in tests),best=max(t["net"] for t in tests),
                    positive=sum(t["net"]>0 for t in tests),flat=sum(t["net"]==0 for t in tests),
                    no_trades=sum(t["trades"]==0 for t in tests),median_trades=med("trades"),
                    median_active_sessions=med("active_sessions"),median_dd_pct=med("dd_pct"),
                    worst_dd_pct=max(t["dd_pct"] for t in tests),median_parent_net=med("parent_net"),
                    median_delta_parent=med("delta"),median_dd_delta=med("dd_delta"),
                    median_removed_net=med("removed_net"),median_other_delta=med("other_delta"),
                    ahead_parent=sum(t["delta"]>0 for t in tests),lower_dd_parent=sum(t["dd_delta"]<0 for t in tests),
                    joint_parent=sum(t["delta"]>0 and t["dd_delta"]<0 for t in tests),
                    ahead_both=sum(t["delta"]>0 and u["delta"]>0 for t,u in zip(tests,other)),
                    positive_both=sum(t["net"]>0 and u["net"]>0 for t,u in zip(tests,other)),
                    positive_without_best_day=sum(t["net"]>t["best_day_net"]+1.e-7 for t in tests),
                    max_ticket_loss=max(t["max_ticket_loss"] for t in tests)))
    return out


def run_all():
    require("MetaTrader5" not in sys.modules,"Unexpected trading SDK")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    audit_context(data)
    check_flags(data)
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    base_plans = dict(data[1]["U04"][1])
    inputs = {skip:restrict(data,skip) for skip in BLOCKS}
    require(base_plans==data[1]["U04"][1],"Mutated controls")
    for skip,masked in inputs.items():
        lo,hi = map(int,skip.split("-"))
        plans = masked[1]["U04"][1]
        require(plans=={i:p for i,p in base_plans.items() if not lo<=int(minutes[i])%86400//3600<hi},
                "Unexpected proposal change")
    refs = {(r["model"],r["scenario"],r["sample"]):r for n in ("fixed","delay")
            for r in read(n,ARCHIVE) if r["model"] in MODELS}
    require(len(refs)==260,"Prior schedule missing")
    rows = []

    def paired(mode,sample,opts):
        for name in MODELS:
            code = name+"-P35"
            base,original = trial(data,clock,code,mode,sample,opts,[],[])
            parent = refs.pop((name,mode,str(sample)))
            require(all(("" if v is None else str(v))==parent[k] for k,v in base.items()),
                    "Unchanged benchmark failed to match")
            for skip,masked in inputs.items():
                t,b = trial(masked,clock,code,mode,sample,opts,[],[])
                require(all(x["session"]!=skip for x in b.ledger),"Omitted interval used for entry")
                removed = [x for x in original.ledger if x["session"]==skip]
                subtotal = round(sum(x["usd"] for x in removed),6)
                delta = round(t["net"]-base["net"],6)
                rows.append(dict(model=name,skip=skip,scenario=mode,sample=sample,code=code,
                    sessions=t["sessions"],trades=t["trades"],buys=t["buys"],sells=t["sells"],
                    active_sessions=t["active_sessions"],net=t["net"],dd_pct=t["dd_pct"],
                    peak_gross=t["peak_gross"],max_ticket_loss=t["max_ticket_loss"],
                    max_session_loss=t["max_session_loss"],best_day=t["best_day"],best_day_net=t["best_day_net"],
                    parent_trades=base["trades"],parent_net=base["net"],parent_dd_pct=base["dd_pct"],
                    delta=delta,dd_delta=round(t["dd_pct"]-base["dd_pct"],6),
                    removed=len(removed),removed_net=subtotal,other_delta=round(delta+subtotal,6)))

    for mode in FIXED:
        paired(mode,"",settings(mode))
    for sample,delays in schedules(minutes):
        timing = Schedule(delays,labels)
        for mode,fixed in (("jitter","main"),("jitter_stress","stress")):
            paired(mode,sample,dict(**settings(fixed),schedule=timing))
    require(not refs,"Controls missing")
    table = summary(rows)
    save("quotes",rows)
    save("quote-summary",table)
    for r in table:
        print(r["model"],r["skip"],r["scenario"],r["median"],r["positive"],
              r["ahead_parent"],r["median_dd_pct"],r["positive_both"])


if __name__=="__main__":
    run_all()
