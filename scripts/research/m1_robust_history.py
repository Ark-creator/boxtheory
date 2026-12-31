"""Freeze a single combination before scoring the later archive."""
from pathlib import Path
from statistics import median
from concurrent.futures import ProcessPoolExecutor
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
import m1_execution_2025 as past
import numpy as np
from m1_robust import CODES,DOC,mask,NAMES,pace,prior,save,focus,run,prepare,require
from m1_lab import EXT_START,EXT_END,JULY,stamp,engine


def fit_inputs():
    st = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    old = prepare(st)
    early = prepare(engine(sim.SOURCE.bars,JULY))
    return (("older",old,past.START,past.END),("early",early,EXT_START,JULY))


def part(codes):
    global FIT
    if "FIT" not in globals():
        FIT = fit_inputs()
    rows = []
    for phase,(m,data),a,b in FIT:
        for code in codes:
            for cost in (1,2):
                r,_ = run(m,data,code,a,b,cost=cost)
                require(r["sessions"]==(80 if phase=="older" else 106),"Short coverage")
                rows.append(dict(phase=phase,cost=cost,**r))
    return rows


def rank(rows):
    summary = []
    for code in CODES:
        g = [t for t in rows if t["code"]==code]
        require(len(g)==len({(r["phase"],r["cost"]) for r in g})==4,"Missing screen")
        score = min(t["net"]/t["sessions"] for t in g)
        worst = max(t["dd_pct"] for t in g)
        fills = min(t["trades"] for t in g)
        summary.append(dict(code=code,mask=mask(code),eligible=score>0 and worst<20 and fills>=40,
                            score=round(score,9),worst_dd=worst,min_trades=fills,
                            rules=" | ".join(s for i,s in NAMES.items() if mask(code)&i)
                            if code!="P12" else "Carry one loss"))
    best = max(summary[3:],key=lambda t:(t["eligible"],t["score"],-t["worst_dd"],
                                       -t["mask"].bit_count(),-t["mask"]))
    for r in summary:
        r["selected"] = r is best
    return summary


def control(row,refs):
    if row["code"] in CODES[:3] and row["phase"]!="early":
        ref = refs[row["code"],row["phase"]]
        require(all(abs(float(ref[k])-row[k])<1e-5 for k in ("sessions","trades","net","dd_pct","partials")),
                "Changed reference "+row["code"])


def refs():
    return {(t["code"],t["phase"]):t for name in ("candles","restored")
            for t in pace.read(name,prior.DOC)}


def select():
    with ProcessPoolExecutor(max_workers=6,initializer=sim.init) as pool:
        rows = [r for g in pool.map(part,[CODES[i::6] for i in range(6)]) for r in g]
    ref = refs()
    for r in rows:
        if r["cost"]==1:
            control(r,ref)
    summary = rank(rows)
    save("development",rows)
    save("selection",summary)
    print("Candidate",next(t for t in summary if t["selected"]),flush=True)


def evaluate(codes):
    global FULL
    if "FULL" not in globals():
        FULL = prepare(engine(sim.SOURCE.bars,EXT_END))
    m,data = FULL
    rows,ledger = [],[]
    for code in codes:
        for phase,opts in (*pace.COSTS,("late",{})):
            row,book = run(m,data,code,JULY if phase=="late" else EXT_START,EXT_END,**opts)
            rows.append(dict(phase=phase,cost=opts.get("cost",1),**row))
            if code in focus() and phase in ("base","late"):
                ledger.extend(dict(code=code,phase=phase,**dict(t,opened=stamp(t["opened"]),
                              closed=stamp(t["closed"]),cut_at=stamp(t["cut_at"]) if t["cut_at"] else None))
                              for t in book.ledger)
    return rows,ledger


def impacts(rows):
    out = []
    for phase in ("older","early","late","base","wide","stress"):
        by = {mask(t["code"]):t for t in rows if t["phase"]==phase and t["code"]!="P12"}
        require(len(by)==32,"Mask coverage")
        for i,name in NAMES.items():
            delta = [float(by[j+i]["net"])-float(by[j]["net"]) for j in by if not j&i]
            dd = [float(by[j+i]["dd_pct"])-float(by[j]["dd_pct"]) for j in by if not j&i]
            out.append(dict(phase=phase,feature=name,bit=i,helped=sum(x>0 for x in delta),
                            tied=sum(x==0 for x in delta),hurt=sum(x<0 for x in delta),
                            median_net_change=round(median(delta),6),median_dd_change=round(median(dd),6),
                            min_net_change=round(min(delta),6),max_net_change=round(max(delta),6)))
    return out


def score():
    print(focus(),flush=True)
    rows = [r for r in pace.read("development",DOC) if r["cost"]=="1"]
    ref,trades = refs(),[]
    with ProcessPoolExecutor(max_workers=7,initializer=sim.init) as pool:
        for group,ledger in pool.map(evaluate,[CODES[i::7] for i in range(7)]):
            for r in group:
                control(r,ref)
            rows.extend(group)
            trades.extend(ledger)
    src = sim.Source()
    _,full = prepare(engine(src.bars,EXT_END))
    m,early = prepare(engine(src.bars,JULY))
    for code in CODES:
        arg,plan,ctx = full[code]
        require(early[code][1]=={i:p for i,p in plan.items() if i<len(m)} and
                early[code][2]=={t:c for t,c in ctx.items() if t<JULY} and
                all(early[code][0][j]=={t for t in arg[j] if t<JULY} for j in (2,3)),
                "Later data changed earlier decisions")
    save("candles",rows)
    save("trades",trades)
    save("effects",impacts(rows))
    print("Verified all controls",len(rows),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=["select","score"])
    (select if parser.parse_args().job=="select" else score)()
