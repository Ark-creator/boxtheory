"""Offline factorial experiment on gold M1 entries, stop timing and loss sizing."""
import argparse
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_pace as prior
from m1_ratchet_rules import MODELS,ENTRIES,TRAILS,CASES,prepare,RatchetBook
from m1_lab import (ROOT,DAY,EXT_START,EXT_END,JULY,TICK_START,END,FINAL,engine,
                    label,stamp,read,require,history,QuoteClock,assert_control,ledger_entries,COSTS)

DOC = ROOT/"docs/research/m1-ratchet-mt5-2026-12-27"
PARTS = DOC/"details"
s = prior.s


def save(name,records,folder=DOC):
    prior.save(name,records,folder)


def tag(case):
    return dict(model=case[0],entry_rule=case[1],trail=case[2],code="-".join(case))


def raw(m,data,case,start,end,*,spread=.22,clock=None,**opts):
    args,plans = data[case[1]]
    b = RatchetBook(case,*args,clock=clock,**opts)
    result = s.replay(b,m,plans,start,end,spread=spread,ticks=clock.tape if clock else None)
    tr = b.ledger
    require(not b.active and result["max_stop_budget_pct"]<=2.0000001 and b.peak_open<=10 and
            abs(sum(t["usd"] for t in tr)-result["net_usd"])<1e-5,"Account mismatch")
    require(all(t["portfolio_pct"]<=3.0000001 and t["projected_day_pct"]>=-3.0000001 and
                t["context"]!="opposite" and t["closed"]//DAY==t["opened"]//DAY and
                t["closed"]-t["opened"]<=3600 and 0<t["planned"]<=t["tier"]*t["basis"]/100+1e-7
                and t["side"]*(t["sl"]-t["original_sl"])>=-1e-8 for t in tr),"Trade budget or stop")
    return result,b


def measure(m,data,case,phase,start,end,**opts):
    result,b = raw(m,data,case,start,end,**opts)
    tr = b.ledger
    require(len(set(t["opened"] for t in tr))==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10,"Daily count")
    r = s.old.risk.measure(b.case,2.,phase,result,b)
    del r["risk_pct"]
    i,j = m["time"].searchsorted([start,end])
    days = np.unique(m["time"][i:j]//DAY)
    w = s.old.weekly(tr,days)
    moved = sum(abs(t["sl"]-t["original_sl"])>1e-8 for t in tr)
    require(b.trailing_exits<=moved<=b.trail_updates and (case[2]!="T0" or moved==0),"Stop audit")
    r.update(**tag(case),positive_weeks=sum(t["net"]>0 for t in w),
             negative_weeks=sum(t["net"]<0 for t in w),weeks=len(w),
             over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in tr),
             moved=moved,stopped=b.trailing_exits,updates=b.trail_updates)
    return r,b,w


def restarts(m,data,case,days,phase,**opts):
    out = []
    for i,(d,z) in enumerate(zip(days,days[4:])):
        r,b = raw(m,data,case,d*DAY,(z+1)*DAY,**opts)
        out.append(dict(**tag(case),phase=phase,first=s.day_label(d),last=s.day_label(z),
                        ordinal=i,net=r["net_usd"],trades=r["closed"],dd=r["equity_drawdown_pct"]))
    return out


def batch_save(name,case,rows):
    save(name+"-"+"-".join(case),rows,PARTS)


def merge(name):
    rows = [t for case in CASES for t in read(name+"-"+"-".join(case),PARTS)]
    save(name,rows)
    return rows


def split(batch,total):
    require(0<=batch<total<=len(CASES),"Bad split")
    return CASES[batch::total]


def development(batch=0,total=1):
    study = engine(s.old.risk.load_extension()[0],JULY)
    m,data = study.f.m,prepare(study)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==106 and (days[-1]+1)*DAY<=JULY,"Early period")
    refs = {(r["code"],r["phase"]):r for r in read("early",prior.DOC)}
    for case in split(batch,total):
        early = []
        for phase,cost in (("early",1),("early_stress",2)):
            r,b,_ = measure(m,data,case,phase,EXT_START,JULY,cost=cost)
            if case[1:]==("E0","T0"):
                assert_control(r,refs[case[0],phase])
            early.append(r)
        batch_save("early",case,early)
        batch_save("early-starts",case,restarts(m,data,case,days,"early"))
    print("Early run complete",batch,flush=True)


def choose():
    early = {(r["code"],r["phase"]):r for r in merge("early")}
    starts = merge("early-starts")
    require(len(early)==120 and len(starts)==6120,"Selection coverage")
    ranks = []
    for case in CASES:
        code = "-".join(case)
        base,stress = [early[code,k] for k in ("early","early_stress")]
        gains = [float(r["net"]) for r in starts if r["code"]==code]
        positive = sum(x>0 for x in gains)
        eligible = (case[1:]!=("E0","T0") and int(base["closed"])>=60 and positive*2>len(gains)
                    and all(float(t["net_usd"])>0 and float(t["equity_drawdown_pct"])<20
                            for t in (base,stress)))
        ranks.append(dict(**tag(case),eligible=eligible,positive=positive,total=len(gains),
                          median=round(median(gains),6),base=float(base["net_usd"]),
                          net_stress=float(stress["net_usd"]),trades=int(base["closed"])))
    winners=[]
    for model in MODELS:
        group = [r for r in ranks if r["model"]==model]
        best = max((r for r in group if r["eligible"]),default=group[0],
                   key=lambda r:(r["positive"],r["median"],r["net_stress"]))
        winners.append(best)
    for t in ranks:
        t["selected"] = t in winners
    save("selection",ranks)
    print(winners,flush=True)


def choices():
    picked = [t["code"] for t in read("selection",DOC) if t["selected"]=="True"]
    require(len(picked)==2,"Run early choice first")
    return picked


def candles(batch=0,total=1):
    choices()
    bars = s.old.risk.load_extension()[0]
    study = engine(bars,EXT_END)
    m,data = study.f.m,prepare(study)
    initial = prepare(engine(bars,JULY))
    for e,(args,plan) in data.items():
        a,p = initial[e]
        require({i:v for i,v in plan.items() if m["time"][i]<JULY}==p and
                all({t for t in args[k] if t<JULY}==a[k] for k in (1,2)),"Signal changed after June")
    days = np.unique(m["time"][m["time"]>=JULY]//DAY).tolist()
    require(len(days)==125,"July coverage")
    refs = {(r["code"],r["phase"]):r for r in read("candles",prior.DOC)}
    for case in split(batch,total):
        rows = []
        for phase,opts in (*COSTS,("late",{})):
            r,b,w = measure(m,data,case,phase,JULY if phase=="late" else EXT_START,EXT_END,
                            log=phase=="base",**opts)
            if case[1:]==("E0","T0"):
                assert_control(r,refs[case[0],phase])
            if phase=="base":
                batch_save("trades",case,list(ledger_entries(b.case,b,**tag(case))))
                batch_save("weekly",case,[dict(**tag(case),**t) for t in w])
                require(len(b.changes)==r["updates"],"Missing changes")
                if b.changes:
                    changes = [dict(**tag(case),**dict(t,opened=stamp(t["opened"]),minute=stamp(t["minute"])))
                               for t in b.changes]
                    batch_save("moves",case,changes)
            rows.append(r)
        batch_save("candles",case,rows)
        batch_save("late-starts",case,restarts(m,data,case,days,"late"))
    print("Candle run complete",batch,flush=True)


def collect_candles():
    rows = merge("candles")
    deals = merge("trades")
    weeks = merge("weekly")
    rest = merge("late-starts")
    require(len(rows)==240 and len(weeks)==60*47 and len(rest)==7260,"Incomplete candles")
    moves = []
    for row in rows:
        if row["phase"]=="base" and int(row["updates"]):
            group = read("moves-"+row["code"],PARTS)
            require(len(group)==int(row["updates"]),"Missing stop history")
            moves.extend(group)
    save("moves",moves)
    print("Merged",len(deals),"trades and",len(moves),"stop changes",flush=True)


def ticks(batch=0,total=1):
    choices()
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Changed quote archive")
    study,clock = engine(bars,FINAL),QuoteClock(tape)
    data,m = prepare(study),study.f.m
    ref = {(r["code"],r["phase"],int(r["check_ms"]),int(r["wire_ms"])):r for r in read("ticks",prior.DOC)}
    main = prior.prev.MAIN
    runs = [("all",TICK_START,FINAL,pre,wire,0,1) for pre,wire in prior.prev.GRID]
    runs.extend([("second",TICK_START,FINAL,*main,150,1),("stress",TICK_START,FINAL,*main,0,2),
                 ("prior",TICK_START,END,*main,0,1),("recent",END,FINAL,*main,0,1),
                 ("lag",TICK_START,FINAL,*main,0,1)])
    for case in split(batch,total):
        rows,trades,orders = [],[],[]
        for phase,a,z,pre,wire,extra,cost in runs:
            r,b,_ = measure(m,data,case,phase,a,z,clock=clock,pre=pre,wire=wire,extra=extra,
                            cost=cost,lag=phase=="lag")
            require(all(q["status"]!="submitted" for q in b.requests) and
                    sum(q["status"]=="filled" for q in b.requests)==r["closed"] and
                    all(q["book_pct"]<=3.0000001 and q["projected"]>=-3.0000001 and
                        q["planned_pct"]<=q["tier"]+1e-7 and not(q["added"] and q["refresh"])
                        for q in b.requests),"Order or size mismatch")
            if case[1:]==("E0","T0"):
                assert_control(r,ref[case[0],"all" if phase=="lag" else phase,pre,wire])
            r.update(check_ms=pre,wire_ms=wire,recheck_ms=extra,
                     refresh_fills=sum(t["refreshed"] for t in b.ledger))
            if phase!="all" or (pre,wire) in (main,(0,0)):
                scenario = ("both" if pre else "instant") if phase=="all" else phase
                trades.extend(ledger_entries(b.case,b,**tag(case),scenario=scenario))
                orders.extend(dict(**tag(case),scenario=scenario,**q) for q in b.requests)
            rows.append(r)
        batch_save("ticks",case,rows)
        batch_save("tick-trades",case,trades)
        batch_save("requests",case,orders)
    print("Quote run complete",batch,flush=True)


def report():
    from m1_ratchet_dashboard import build
    from m1_ratchet_attribution import main as attribute
    chosen = choices()
    collect_candles()
    attribute()
    ticks = merge("ticks")
    merge("tick-trades")
    merge("requests")
    candles = {(r["code"],r["phase"]):r for r in read("candles",DOC)}
    late = read("late-starts",DOC)
    effects = {r["code"]:r for r in read("stop-summary",DOC)}
    require(len(ticks)==1260 and len(candles)==240 and len(effects)==60,"Incomplete coverage")
    rows = {}
    for case in CASES:
        model,entry,trail = case
        code = "-".join(case)
        original = "-".join((model,"E0","T0"))
        same_entry = "-".join((model,entry,"T0"))
        base,wide,stress,july = [candles[code,p] for p in ("base","wide","stress","late")]
        values = [float(t["net"]) for t in late if t["code"]==code]
        require(len(values)==121,"Missing later starts")
        q = [r for r in ticks if r["code"]==code]
        grid = {(int(r["check_ms"]),int(r["wire_ms"])):r for r in q if r["phase"]=="all"}
        other = {r["phase"]:r for r in q if r["phase"]!="all"}
        require(set(grid)==set(prior.prev.GRID) and len(other)==5,"Missing timing")
        main = grid[prior.prev.MAIN]
        e = effects[code]
        require(int(e["moved"])==int(base["moved"]) and
                int(e["stop_exits"])==int(base["stopped"]),"Stop attribution mismatch")
        r = dict(model=model,entry=entry,trail=trail,code=code,entry_name=ENTRIES[entry],
                 trail_name=TRAILS[trail],selected=code in chosen,
                 net=float(base["net_usd"]),dd=float(base["equity_drawdown_pct"]),trades=int(base["closed"]),
                 positive_weeks=int(base["positive_weeks"]),negative_weeks=int(base["negative_weeks"]),
                 weeks=int(base["weeks"]),moved=int(base["moved"]),stopped=int(base["stopped"]),
                 stress_net=float(stress["net_usd"]),stress_dd=float(stress["equity_drawdown_pct"]),
                 wide_net=float(wide["net_usd"]),late_net=float(july["net_usd"]),
                 positive5=sum(x>0 for x in values),total5=len(values),median5=median(values),
                 worst5=min(values),at_least25=sum(x>=25 for x in values),
                 quote_net=float(main["net_usd"]),fills=int(main["closed"]),
                 quote_moved=int(main["moved"]),quote_stopped=int(main["stopped"]),
                 instant_net=float(grid[0,0]["net_usd"]),recheck_net=float(other["second"]["net_usd"]),
                 quote_stress=float(other["stress"]["net_usd"]),lag_net=float(other["lag"]["net_usd"]),
                 first8=float(other["prior"]["net_usd"]),last7=float(other["recent"]["net_usd"]),
                 green_timings=sum(float(t["net_usd"])>0 for t in grid.values()),
                 direct_change=round(float(e["direct_change_usd"]),6))
        rows[code] = r
        anchor,naked = rows[original],rows[same_entry]
        r.update(net_vs_original=round(r["net"]-anchor["net"],6),
                 net_vs_fixed=round(r["net"]-naked["net"],6),
                 quote_vs_fixed=round(r["quote_net"]-naked["quote_net"],6),
                 dd_vs_fixed=round(r["dd"]-naked["dd"],6))
        checks = {k:r[k]>anchor[k] for k in ("positive5","median5","late_net")}
        checks.update(drawdown=max(r["dd"],r["stress_dd"])<20,
                      weekly=r["positive_weeks"]>r["negative_weeks"],
                      candles=min(r["net"],r["stress_net"],r["wide_net"])>0)
        r["candle_pass"] = all(checks.values())
        checks.update({k:r[k]>0 for k in ("instant_net","quote_net","recheck_net","quote_stress","first8","last7")})
        checks["fills"] = r["fills"]>=20
        r["passed"],r["failed"] = all(checks.values())," ".join(k for k,v in checks.items() if not v)
    save("summary",list(rows.values()))
    build()
    print("Rows",len(rows),"passed",sum(r["passed"] for r in rows.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parts = ("development","choose","candles","ticks","report","focus")
    parser.add_argument("--part",choices=(*parts,"all"),default="all")
    parser.add_argument("--batch",nargs=2,type=int,default=(0,1),metavar=("NUMBER","TOTAL"))
    opts = parser.parse_args()
    if opts.part not in ("development","candles","ticks") and opts.batch!=(0,1):
        parser.error("Use --batch only with development, candles or ticks")
    for name in parts:
        if opts.part in ("all",name):
            if name=="focus":
                from m1_ratchet_focus import run
                run()
            elif name in ("development","candles","ticks"):
                globals()[name](*opts.batch)
            else:
                globals()[name]()


if __name__=="__main__":
    main()
