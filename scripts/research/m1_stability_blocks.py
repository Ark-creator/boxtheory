"""Paired weekday resampling of MT5 quote days and two December 23 substitutions."""
from pathlib import Path
from statistics import median
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_stability import DOC as STUDY, prepare,run
from m1_scenarios_quotes import SESSIONS, build,source,save
from m1_lab import DAY,FINAL,TICK_START,label,require,engine,read,stamp

DOC = STUDY/"blocks"
CODES = ("T01A","U01B","J12","K11","K06","U04")
SEED = 20261230
SCENARIOS = ("base","dec09","dec16")


def draws(days):
    """One 42-session draw per path, paired across substitutions and strategies."""
    rng = np.random.default_rng(SEED)
    source_days = {w:[j for j,d in enumerate(days) if d//DAY%7==w]
                   for w in {d//DAY%7 for d in days}}
    require(len(source_days)==5 and all(len(x)==3 for x in source_days.values()),"Weekday counts")
    old = days.index(label("2026-12-23"))
    alternatives = (old,days.index(label("2026-12-09")),days.index(label("2026-12-16")))
    seen = set()
    for path in range(1,33):
        picks = tuple(source_days[t//DAY%7][j] for t,j in zip(SESSIONS,rng.integers(3,size=42)))
        require(picks not in seen,"Duplicate quote path")
        seen.add(picks)
        until = SESSIONS[picks.index(old)] if old in picks else SESSIONS[-1]+DAY
        for case,new in zip(SCENARIOS,alternatives,strict=True):
            draw = tuple(new if i==old else i for i in picks)
            require(all((days[j]-t)%(7*DAY)==0 for t,j in zip(SESSIONS,draw,strict=True))
                    and (case=="base" or old not in draw),"Weekday pairing")
            yield path,case,draw,picks.count(old),until


def verify_prefix(bars,full):
    """Cut the price sequence at 21 days and compare the earlier model inputs."""
    end = SESSIONS[21]
    m,early = prepare(engine(bars,end))
    require(np.array_equal(full[0][:len(m)],m),"Prefix bars")
    for code in ("T01","U01","U04"):
        args,plans,meta = full[1][code]
        x,y,z = early[code]
        require({i:p for i,p in plans.items() if i<len(m)}==y
                and {t:c for t,c in meta.items() if t<end}==z
                and all({t for t in args[j] if t<end}==x[j] for j in (2,3)),
                "Later prices changed earlier signals")


def audit(b):
    require(b.leverage==500 and b.initial==1000 and not b.active and
            abs(sum(t["usd"] for t in b.ledger)+1000-b.balance)<1e-6,"Account check")
    for t in b.ledger:
        lots = t["lots"]
        require(.01<=lots<=1000 and abs(round(lots*100)-lots*100)<1e-6
                and 0<t["planned"]<=t["basis"]*t["tier"]/100+1e-7 and t["tier"]<=2
                and t["opened"]//DAY==t["closed"]//DAY,"Lot or risk check")
    return dict(min_lots=min((t["lots"] for t in b.ledger),default=0.),
                max_lots=max((t["lots"] for t in b.ledger),default=0.))


def simulate(raw,picks,sessions,warm,until=None,codes=CODES):
    m,quotes,days = raw
    bars,clock = build(m,quotes,days,picks,sessions,warm)
    data = prepare(engine(bars,sessions[-1]+DAY))
    if until is not None:
        verify_prefix(bars,data)
    runs,prefix = {},{}
    for code in codes:
        solver = run
        if code=="F2":
            from m1_stability_pause import run as solver
        r,b = solver(data,code,sessions[0],sessions[-1]+DAY,clock=clock,
                  pre=150,wire=250,extra=0,cost=1)
        require(r["sessions"]==len(sessions),"Incomplete account")
        runs[code] = dict(**r,**audit(b),touched_4x=r["peak_closed"]>=4000,
                          flat_4x=r["peak_flat"]>=4000,finished_4x=r["balance"]>=4000)
        if until is not None:
            prefix[code] = [t for t in b.ledger if t["opened"]<until]
    return runs,prefix


def summarize(rows,codes=CODES):
    output = []
    for case in SCENARIOS:
        for code in codes:
            g = [r for r in rows if (r["scenario"],r["code"])==(case,code)]
            require(len(g)==len({r["path"] for r in g})==32,"Incomplete paired sample")
            balances = [r["balance"] for r in g]
            output.append(dict(code=code,scenario=case,paths=len(g),
                profitable=sum(v>1000 for v in balances),flat=balances.count(1000),
                worst=min(balances),median=round(median(balances),6),best=max(balances),
                median_dd=round(median(r["dd_pct"] for r in g),6),
                max_dd=max(r["dd_pct"] for r in g),median_trades=median(r["trades"] for r in g),
                peak_closed=max(r["peak_closed"] for r in g),
                touched_4x=sum(r["touched_4x"] for r in g),flat_4x=sum(r["flat_4x"] for r in g),
                finished_4x=sum(r["finished_4x"] for r in g),
                lower=sum(r["delta"]<0 for r in g),higher=sum(r["delta"]>0 for r in g),
                median_delta=round(median(r["delta"] for r in g),6),
                changed_paths=sum(r["dec23_count"]>0 for r in g),
                turned_loss=sum(r["turned_loss"] for r in g)))
    return output


def main(follow=False):
    prefix = "follow-" if follow else ""
    codes = ("F2",) if follow else CODES
    raw = source()
    days = raw[2]
    refs = {t["code"]:t for t in read("quotes",STUDY/"pause" if follow else STUDY) if t["phase"]=="main"}
    original,_ = simulate(raw,tuple(range(15)),days,TICK_START,codes=codes)
    if follow:
        j12 = {(int(x["path"]),x["scenario"]):x for x in read("paths",DOC) if x["code"]=="J12"}
    for code,r in original.items():
        require(all(abs(float(refs[code][k])-r[k])<1e-5 for k in
                    ("trades","buys","sells","net","dd_pct")),"Historical control changed")
    result,order = [],[]
    for path,case,picks,count,cut in draws(days):
        runs,earlier = simulate(raw,picks,SESSIONS,FINAL,cut,codes)
        if case=="base":
            primary,before = runs,earlier
        else:
            require(earlier==before and (count or runs==primary),"Earlier trades changed")
        for code,r in runs.items():
            ref = primary[code]
            result.append(dict(path=path,scenario=case,dec23_count=count,**r,
                               delta=round(r["balance"]-ref["balance"],6),
                               dd_delta_pp=round(r["dd_pct"]-ref["dd_pct"],6),
                               turned_loss=ref["balance"]>1000>r["balance"]))
            if follow:
                control = j12[path,case]
                dn = round(r["balance"]-float(control["balance"]),6)
                dd = round(r["dd_pct"]-float(control["dd_pct"]),6)
                result[-1].update(delta_j12=dn,dd_delta_j12=dd,joint_j12=dn>0 and dd<0)
        order.extend(dict(path=path,scenario=case,session=i+1,date=stamp(t)[:10],
                          source_day=stamp(days[idx])[:10]) for i,(t,idx)
                     in enumerate(zip(SESSIONS,picks,strict=True)))
        if case==SCENARIOS[-1]:
            print("Paired path",path,flush=True)
    totals = summarize(result,codes)
    if follow:
        require(order==[{k:str(v) if k not in ("path","session") else int(v) for k,v in r.items()}
                        for r in read("schedule",DOC)],"Follow-up path mismatch")
        for t in totals:
            g = [x for x in result if x["scenario"]==t["scenario"]]
            t.update(joint_j12=sum(x["joint_j12"] for x in g),
                     median_delta_j12=round(median(x["delta_j12"] for x in g),6))
    for name,rows in (("controls",list(original.values())),("paths",result),
                      ("schedule",order),("summary",totals)):
        if not (follow and name=="schedule"):
            save(prefix+name,rows,DOC)
    for r in totals:
        print(r["code"],r["scenario"],r["profitable"],r["median"],r["max_dd"],flush=True)


if __name__=="__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--follow",action="store_true")
    main(ap.parse_args().follow)
