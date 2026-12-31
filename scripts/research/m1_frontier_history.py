"""Freeze a single combination before scoring the later archive."""
from pathlib import Path
from statistics import mean
from concurrent.futures import ProcessPoolExecutor
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_scenarios as sim
import m1_execution_2025 as past
import numpy as np
from m1_frontier import CODES,DOC,parent,number,NAMES,pace,old,save,focus,run,prepare,require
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
    lookup = {(t["code"],t["phase"],t["cost"]):t for t in rows}
    summary = []
    for code in CODES:
        g = [t for t in rows if t["code"]==code]
        require(len(g)==len({(r["phase"],r["cost"]) for r in g})==4,"Missing screen")
        gains = []
        for t in g:
            ref = lookup[parent(code),t["phase"],t["cost"]]
            gains.append((t["net"]-ref["net"])/10-(t["dd_pct"]-ref["dd_pct"]))
        worst = max(t["dd_pct"] for t in g)
        fills = min(t["trades"] for t in g)
        eligible = number(code)>0 and min(t["net"] for t in g)>0 and worst<20 and fills>=40
        summary.append(dict(code=code,parent=parent(code),eligible=eligible,score=round(min(gains),8),
                            average=round(mean(gains),8),worst_dd=worst,min_trades=fills,
                            description=NAMES.get(number(code),"Unchanged control")))
    best = min(summary[5:],key=lambda t:(not t["eligible"],-t["score"],-t["average"],
               t["worst_dd"],number(t["code"])>=13,t["code"]))
    for r in summary:
        r["selected"] = r is best
    return summary


def control(row,refs):
    if row["code"] in CODES[:5]:
        ref = refs[row["code"],row["phase"]]
        require(all(abs(float(ref[k])-row[k])<1e-5 for k in ("sessions","trades","net","dd_pct","partials")),
                "Changed reference "+row["code"])


def refs():
    return {(t["code"],t["phase"]):t for t in pace.read("candles",old.DOC)}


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
            if phase in ("base","late"):
                ledger.extend(dict(code=code,phase=phase,**dict(t,opened=stamp(t["opened"]),
                              closed=stamp(t["closed"]),cut_at=stamp(t["cut_at"]) if t["cut_at"] else None))
                              for t in book.ledger)
    return rows,ledger


def impacts(rows):
    out = []
    for phase in ("older","early","late","base","wide","stress"):
        by = {t["code"]:t for t in rows if t["phase"]==phase}
        require(set(by)==set(CODES),"Coverage")
        for code in CODES[5:]:
            ref,cur = by[parent(code)],by[code]
            gain = round(float(cur["net"])-float(ref["net"]),6)
            drop = round(float(ref["dd_pct"])-float(cur["dd_pct"]),6)
            out.append(dict(phase=phase,code=code,parent=parent(code),net_change=gain,
                            dd_reduction_pp=drop,joint=gain>0 and drop>0))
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
