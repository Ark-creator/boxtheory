"""Choose one variant per family on earlier data before comparing late or quote results."""
from concurrent.futures import ProcessPoolExecutor
from statistics import median,mean
from pathlib import Path
import sys
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_scenarios as sim
import m1_execution_2025 as past
from m1_lab import EXT_START,EXT_END,JULY,engine
from m1_stability import (CODES,DESC,BASE,PARENTS,DAY,number,parent,run,prepare,save,read,
                          require,stamp,focus,f)


def older():
    return prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0])


def train(part):
    panels = (("older",older(),past.START,past.END,80),
              ("early",prepare(engine(sim.SOURCE.bars,JULY)),EXT_START,JULY,106))
    rows = []
    for phase,data,a,z,n in panels:
        days = np.unique(data[0]["time"]//DAY)
        require(len(days)==n,"Training days")
        mid = int(days[n//2])*DAY
        for cost,opts in sim.COSTS.items():
            for block,start,end in (("whole",a,z),("first",a,mid),("second",mid,z)):
                for c in part:
                    r,b = run(data,c,start,end,**opts)
                    require(r["sessions"]==(n if block=="whole" else n//2),"Half coverage")
                    rows.append(dict(phase=phase,cost=cost,block=block,**r))
    return rows


def rank(rows):
    refs = {(t["phase"],t["cost"],t["block"],t["code"]):t for t in rows}
    require(len(refs)==len(rows)==12*len(CODES),"Sample coverage")
    summary = []
    for c in CODES:
        values,whole,changed = [],[],False
        for r in rows:
            if r["code"]!=c:
                continue
            b = refs[r["phase"],r["cost"],r["block"],parent(c)]
            changed |= any(r[k]!=b[k] for k in ("net","dd_pct","trades"))
            if r["block"]=="whole":
                whole.append(r)
            else:
                values.append(round((r["net"]-b["net"])/10+b["dd_pct"]-r["dd_pct"],8))
        require(len(whole)==4 and len(values)==8,"Half count")
        dd = max(t["dd_pct"] for t in whole)
        ok = (changed and dd<15 and min(t["trades"] for t in whole)>=30 and
              min(t["net"] for t in whole if t["cost"]=="base")>0)
        summary.append(dict(code=c,parent=parent(c),description=DESC[number(c)],changed=changed,
                   eligible=ok,score=round(mean(sorted(values)[:2]),8),typical=round(median(values),8),
                   peak_dd=dd,selected=False))
    for tag in PARENTS:
        chosen = min((r for r in summary if r["code"].startswith(tag) and r["changed"]),
                     key=lambda r:(not r["eligible"],-r["score"],-r["typical"],r["peak_dd"],r["code"]))
        chosen["selected"] = True
    return summary


def select():
    with ProcessPoolExecutor(max_workers=7,initializer=sim.init) as pool:
        rows = [r for sub in pool.map(train,[CODES[i::7] for i in range(7)]) for r in sub]
    summary = rank(rows)
    save("development",rows)
    save("selection",summary)
    print("Development leaders",*[r for r in summary if r["selected"]],flush=True)


def evaluate(part):
    data = prepare(engine(sim.SOURCE.bars,EXT_END))
    rows,details = [],[]
    for phase,lo,opts in (("late",JULY,{}),("base",EXT_START,{}),("stress",EXT_START,sim.COSTS["stress"])):
        for c in part:
            r,b = run(data,c,lo,EXT_END,**opts)
            require(r["sessions"]==(125 if phase=="late" else 231),"Archive size")
            rows.append(dict(phase=phase,**r))
            if phase=="base":
                details.extend(dict(code=c,**dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))
                               for t in b.ledger)
    return rows,details


def score():
    print(focus(),flush=True)
    rows = [{k:v for k,v in r.items() if k not in ("block","cost")} for r in read("development")
            if r["cost"]=="base" and r["block"]=="whole"]
    trades = []
    with ProcessPoolExecutor(max_workers=7,initializer=sim.init) as pool:
        for subset,detail in pool.map(evaluate,[CODES[i::7] for i in range(7)]):
            rows.extend(subset)
            trades.extend(detail)
    refs = {(t["phase"],t["code"]):t for t in f.pace.read("candles",f.DOC)
            if t["phase"]!="stress"}
    for key in ("exits/development","exits/recheck"):
        for t in f.pace.read(key,f.DOC):
            if t.get("cost","1")=="1":
                refs["stress" if t["phase"]=="combined" else t["phase"],t["code"]] = t
    for r in rows:
        pair = r["phase"],r["code"]
        if pair in refs:
            require(all(float(r[k])==float(refs[pair][k]) for k in ("trades","net","dd_pct")),
                    "Historical control mismatch")
    src = sim.Source()
    m,early = prepare(engine(src.bars,JULY))
    _,full = prepare(engine(src.bars,EXT_END))
    for c,(args,plans,ctx) in full.items():
        require(early[c][1]=={i:p for i,p in plans.items() if i<len(m)} and
                early[c][2]=={t:v for t,v in ctx.items() if t<JULY} and
                all(early[c][0][j]=={t for t in args[j] if t<JULY} for j in (2,3)),
                "Prefix changed")
    require(len({(r["phase"],r["code"]) for r in rows})==len(rows)==len(CODES)*5,"Scoring rows")
    save("history",rows)
    save("trades",trades)
    print("Accounts",len(rows),"ledger",len(trades),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job",choices=("select","score"))
    (select if parser.parse_args().job=="select" else score)()
