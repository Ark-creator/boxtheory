"""Offline 42-session U04 quote resampling with paired timing and risk settings."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from m1_exposure4 import prepare,run
from m1_exposure4_quotes import DOC as ARCHIVE,measure
from m1_lab import DAY,FINAL,ROOT,TICK_START,engine,read,require,stamp
from m1_robust_quotes import Schedule,SETTINGS,settings
from m1_scenarios_quotes import SESSIONS,build,source,save
from m1_climate_quotes import draws as climate
from m1_scenarios_quotes import draws as scenarios
from m1_stability_blocks import draws as stability

DOC = ROOT/"docs/research/m1-u04future-mt5-2026-12-27/quotes"
CODES = ("U04-P20","U04-P35","U04-P40")
SEED = 2026122711
COUNT = 48
START,CUT,END = SESSIONS[0],SESSIONS[21],SESSIONS[-1]+DAY


def draws(days):
    rng = np.random.default_rng(SEED)
    seen = {tuple(p) for source_draw in (scenarios,climate) for _,p in source_draw(days)}
    seen.update(tuple(p) for _,_,p,_,_ in stability(days))
    for path in range(1,COUNT+1):
        block = 1 if path%2 else 3
        picks = []
        while len(picks)<len(SESSIONS):
            for size in range(min(block,len(SESSIONS)-len(picks)),0,-1):
                starts = [s for s in range(len(days)-size+1)
                          if all((days[s+k]-SESSIONS[len(picks)+k])%(7*DAY)==0 for k in range(size))]
                if starts:
                    s = int(rng.choice(starts))
                    picks.extend(range(s,s+size))
                    break
            else:
                raise ValueError("Cannot match weekdays")
        require(tuple(picks) not in seen and all((days[i]-d)%(7*DAY)==0
                for d,i in zip(SESSIONS,picks,strict=True)),"Repeated or mismatched path")
        seen.add(tuple(picks))
        yield path,block,picks


def timing(path,minutes):
    """Delays drawn before replay from a separate stream per path."""
    rng = np.random.default_rng([SEED,1,path])
    times = list(map(int,minutes))
    pairs = dict(zip(times,zip(rng.integers(50,301,len(times)).tolist(),
                               rng.integers(100,501,len(times)).tolist())))
    return Schedule(pairs,{t:stamp(t) for t in times})


def controls(raw):
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    data = prepare(engine(bars,FINAL))
    refs = {(r["code"],r["scenario"]):r for r in read("fixed",ARCHIVE) if r["code"] in CODES}
    rows = []
    for code in CODES:
        for case in SETTINGS:
            r,b = run(*data,code,TICK_START,FINAL,clock=clock,**settings(case))
            ref = refs.pop((code,case))
            require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                        ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","peak_fill")),
                    "Archived control changed")
            rows.append(dict(scenario=case,**r))
    require(not refs and len(rows)==18,"Missing quote controls")
    save("controls",rows,DOC)


def simulate(raw,path,block,picks,events):
    bars,clock = build(*raw,picks,SESSIONS,FINAL)
    data = prepare(engine(bars,END))
    schedule = timing(path,data[0]["time"])
    prefix = prepare(engine(bars,CUT)) if path<=2 else None
    out = []
    for mode in ("main","jitter"):
        opts = settings("main")
        if mode=="jitter":
            opts["schedule"] = schedule
        for code in CODES:
            tag = dict(path=path,block=block,scenario=mode,code=code)
            r,b = run(*data,code,START,END,clock=clock,**opts)
            a = measure(b,opts,tag,events)
            require(r["sessions"]==42 and len(b.ledger)==r["buys"]+r["sells"]
                    and all(START<=t["opened"]<=t["closed"]<END for t in b.ledger),"Account coverage")
            first = [t for t in b.ledger if t["closed"]<CUT]
            if prefix is not None:
                early,check = run(*prefix,code,START,CUT,clock=clock,**opts)
                require(check.ledger==first and early["sessions"]==21,"Future data changed earlier trades")
            usd = Counter()
            for t in b.ledger:
                usd[t["opened"]//DAY] += t["usd"]
            x,y = [round(sum(usd[t//DAY] for t in s),6) for s in (SESSIONS[:21],SESSIONS[21:])]
            require(abs(x+y-r["net"])<1e-5 and abs(1000+x+y-b.balance)<1e-5,"Cash discrepancy")
            out.append({**tag,**r,**a,"first_net":x,"second_net":y,"both_positive":x>0 and y>0,
                        "first_trades":len(first),"second_trades":len(b.ledger)-len(first),
                        "up_days":sum(v>0 for v in usd.values()),"active_days":len(usd),
                        "worst_day":round(min([0.,*usd.values()]),6),
                        "best_day":round(max([0.,*usd.values()]),6),
                        "touched_4x":r["peak_closed"]>=4000,"finished_4x":b.balance>=4000})
    return out


def summarize(rows):
    index = {(r["path"],r["scenario"],r["code"]):r for r in rows}
    require(len(index)==len(rows)==COUNT*6,"Incomplete matrix")
    out = []
    for block in (0,1,3):
        for mode in ("main","jitter"):
            for code in CODES:
                g = [r for r in rows if (mode,code)==(r["scenario"],r["code"]) and
                     (not block or r["block"]==block)]
                require(len(g)==(COUNT//2 if block else COUNT),"Unbalanced paths")
                ref = [index[r["path"],mode,CODES[0]] for r in g]
                net = [r["net"] for r in g]
                out.append(dict(code=code,scenario=mode,block=block,paths=len(g),
                    first_positive=sum(r["first_net"]>0 for r in g),
                    second_positive=sum(r["second_net"]>0 for r in g),
                    both_positive=sum(r["both_positive"] for r in g),
                    positive=sum(v>0 for v in net),flat=net.count(0),negative=sum(v<0 for v in net),
                    first_median=round(median(r["first_net"] for r in g),6),
                    second_median=round(median(r["second_net"] for r in g),6),
                    worst=min(net),median=round(median(net),6),best=max(net),
                    median_dd_pct=round(median(r["dd_pct"] for r in g),6),
                    worst_dd_pct=max(r["dd_pct"] for r in g),
                    dd20=sum(r["dd_pct"]>=20 for r in g),
                    median_trades=median(r["trades"] for r in g),
                    max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                    runs_over4=sum(r["over4_ticket_loss"]>0 for r in g),
                    touched_4x=sum(r["touched_4x"] for r in g),finished_4x=sum(r["finished_4x"] for r in g),
                    ahead_p20=sum(a["net"]>b["net"] for a,b in zip(g,ref)),
                    joint_p20=sum(a["net"]>b["net"] and a["dd_pct"]<b["dd_pct"] for a,b in zip(g,ref)),
                    both_timings=sum(r["net"]>0 and index[r["path"],"main" if mode=="jitter" else "jitter",code]["net"]>0 for r in g)))
    return out


def main():
    begin = time.perf_counter()
    raw = source()
    controls(raw)
    rows,order,events = [],[],[]
    for path,block,picks in draws(raw[2]):
        rows.extend(simulate(raw,path,block,picks,events))
        order.extend(dict(path=path,block=block,session=j,date=stamp(dest)[:10],source_date=stamp(raw[2][idx])[:10])
                     for j,(dest,idx) in enumerate(zip(SESSIONS,picks,strict=True),1))
        if path%4==0 or path==1:
            print(path,round(time.perf_counter()-begin,1),"seconds",flush=True)
    summary = summarize(rows)
    for name,items in (("paths",rows),("schedule",order),("summary",summary),("overruns",events)):
        if items:
            save(name,items,DOC)
    for r in summary[:6]:
        print(r["code"],r["scenario"],r["positive"],r["both_positive"],r["median"],r["worst_dd_pct"])


if __name__=="__main__":
    main()
