"""Run L21 entry-only experiments on the local XAUUSD-STDc archives."""
import argparse
import sys
from collections import Counter
from functools import partial
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_entry_rules import inputs, daily, choose, apply_schedule, FIXED, WF, CASES, MONTHS
from m1_adds import AddBook, TIMINGS, replay, DOC as CONTROL
from m1_lab import (ROOT, DAY, JULY, EXT_START, EXT_END, TICK_START, END, FINAL, engine,
                    label, read, require, write, history, QuoteClock, stamp, COSTS,
                    assert_control, check_windows, ledger_entries)

DOC = ROOT/"docs/research/m1-entry-mt5-2026-12-26"


def save(name,rows):
    require(len(rows)>0,"Missing "+name)
    write(name+".csv",rows,DOC)


def candles():
    import m1_execution_2025 as earlier
    from m1_history_extension import load_extension
    from m1_quality import january,JAN
    bars,_ = load_extension()
    study = engine(bars,EXT_END)
    prior = {r["phase"]:r for r in read("candles",CONTROL) if r["test"]=="L21"}
    plans,hot = inputs(study)
    factory = partial(AddBook,hot=hot)
    m = study.f.m
    days = np.unique(m["time"]//DAY).tolist()
    rows,windows,stats,checks,trades,monthly,points,rankings = [],[],[],[],[],[],[],[]
    series = {(c.name,mode):{} for c in FIXED for mode in ("base","stress")}
    def record(key,mode,dates,book):
        history = series[key,mode]
        obs = daily(dates,book.ledger)
        require(not history.keys() & obs.keys(),"Overlapping score sessions")
        history.update(obs)
        points.extend(dict(test=key,mode=mode,session=stamp(day*DAY)[:10],
                           log_return=value,trades=count) for day,(value,count) in obs.items())

    old,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    for tag,data,a,b,n in (("older",old,earlier.START,earlier.END,80),
                            ("jan",january(bars),JAN,EXT_START,17)):
        signals,active = inputs(data)
        dates = np.unique(data.f.m["time"]//DAY).tolist()
        require(len(dates)==n,"Bad earlier dates")
        for case in FIXED:
            for mode,opts in (("base",{}),("stress",dict(cost=2))):
                phase = tag if mode=="base" else tag+"_stress"
                r,book = replay(case,data,signals,partial(AddBook,hot=active),phase,a,b,**opts)
                if case.name=="L21" and mode=="base":
                    assert_control(r,prior[tag])
                require(r["days"]==n, "Unexpected training days")
                record(case.name,mode,dates,book)
                rows.append(r)
        print("Earlier period",tag,"complete",flush=True)
    excluded = {label(d)//DAY for d in ("2026-03-18","2026-03-19")}
    for c in CASES:
        k = c.name
        if c==WF:
            require(all(len(obs)==328 for obs in series.values()),"Training history")
            schedule = {}
            for month in MONTHS:
                schedule[month],scores = choose(series,month)
                rankings.extend(scores)
            plans[k] = apply_schedule(m,plans,schedule)
            print("Monthly choices",schedule,flush=True)
        trim = {k:{i:p for i,p in plans[k].items() if m["time"][i]//DAY not in excluded}}
        for phase,cost in (*COSTS,("omit",{}),("late",{})):
            start = JULY if phase=="late" else EXT_START
            r,book = replay(c,study,trim if phase=="omit" else plans,factory,phase,start,EXT_END,**cost)
            if k=="L21" and phase in prior:
                assert_control(r,prior[phase])
            rows.append(r)
            if c!=WF and phase in ("base","stress"):
                record(k,phase,days,book)
            if phase!="base":
                continue
            require(r["days"]==231 and not r["volume_skips"] and not r["margin_skips"],"Restart assumptions")
            check_windows(c,m,plans[k],days,book,"base",.22,windows,stats,checks,book_type=factory)
            trades.extend(ledger_entries(c,book))
            months = Counter({month:0. for month in MONTHS})
            for t in book.ledger:
                months[stamp(t["closed"])[:7]]+=t["usd"]
            monthly.extend(dict(test=k,month=date,net=round(v,6)) for date,v in months.items())
    for name,result in [("candles",rows),("windows",windows),("window-summary",stats),
                        ("window-audit",checks),("trades",trades),("monthly",monthly),
                        ("daily",points),("choices",rankings)]:
        save(name,result)
    print("Candle runs",len(rows),"window restarts",len(windows))


def ticks():
    schedule = {r["month"]:r["test"] for r in read("choices",DOC) if r["selected"]=="True"}
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Tick archive")
    clock = QuoteClock(tape)
    study = engine(bars,FINAL)
    plans,hot = inputs(study)
    plans[WF.name] = apply_schedule(study.f.m,plans,schedule)
    prev = {(r["phase"],r["timing"]):r for r in read("ticks",CONTROL) if r["test"]=="L21"}
    phases = [("prior",TICK_START,END,8),("recent",END,FINAL,7),("all",TICK_START,FINAL,15)]
    rows,orders,trades = [],[],[]
    for c in CASES:
        for mode,pre,wire in TIMINGS:
            factory = partial(AddBook,hot=hot,clock=clock,pre=pre,transport=wire)
            for phase,a,b,n in phases:
                r,book = replay(c,study,plans,factory,phase,a,b,offset=0,ticks=tape)
                if c.name=="L21":
                    assert_control(r,prev[phase,mode])
                require(r["days"]==n,"Quote day count")
                status = Counter(x["status"] for x in book.requests)
                exposures = [x["fill_stop_pct"] for x in book.requests if x["status"]=="filled"]
                require(len(exposures)==r["closed"] and not status["submitted"],"Fill mismatch")
                rows.append(dict(**r,timing=mode,check_ms=pre,wire_ms=wire,
                                 prepared=len(book.requests),changed=status["quote_changed"],
                                 late=status["late"],invalid=status["arrival_bracket"],
                                 failed_margin=status["arrival_margin"],
                                 peak_fill_risk=round(max(exposures,default=0.),6),
                                 excess_at_fill=sum(v>.5000001 for v in exposures)))
                if phase=="all":
                    orders.extend(dict(test=c.name,timing=mode,**x) for x in book.requests)
                    trades.extend(ledger_entries(c,book,timing=mode))
        print("Quotes complete",c.name,flush=True)
    save("ticks",rows)
    save("requests",orders)
    save("tick-trades",trades)
    print("Tick replays",len(rows),"order requests",len(orders),"fills",len(trades))


def paired_windows(windows):
    by = {c.name:{} for c in CASES}
    for r in windows:
        key = (int(r["months"]),r["start"],r["end_exclusive"])
        require(key not in by[r["test"]],"Duplicate window")
        by[r["test"]][key] = float(r["end_usd"])
    baseline = by["L21"]
    rows = {}
    for name,values in by.items():
        require(values.keys()==baseline.keys(),"Unmatched dates")
        for months,count in ((1,210),(2,189)):
            keys = [k for k in baseline if k[0]==months]
            require(len(keys)==count,"Window count")
            changes = [round(values[k]-baseline[k],6) for k in keys]
            rows[name,months] = dict(test=name,months=months,windows=count,
                ahead=sum(d>0 for d in changes),behind=sum(d<0 for d in changes),
                tied=changes.count(0),median_delta=round(median(changes),6),
                avoided_loss=sum(baseline[k]<1000<=values[k] for k in keys),
                new_loss=sum(values[k]<1000<=baseline[k] for k in keys))
    return rows


def report():
    bars = {(r["test"],r["phase"]):r for r in read("candles",DOC)}
    tick = {(r["test"],r["phase"],r["timing"]):r for r in read("ticks",DOC)}
    win = {(r["test"],int(r["months"])):r for r in read("window-summary",DOC)}
    require((len(bars),len(tick),len(win))==(104,216,24),"Incomplete runs")
    pairs = paired_windows(read("windows",DOC))
    save("paired",list(pairs.values()))
    rows = []
    for c in CASES:
        k = c.name
        def net(phase):
            return float(bars[k,phase]["net_usd"])
        def price(mode,phase="all"):
            return float(tick[k,phase,mode]["net_usd"])
        b,two = bars[k,"base"],win[k,2]
        dd = float(b["equity_drawdown_pct"])
        qty = int(tick[k,"all","instant"]["closed"])
        issues = [p for p in ("late","wide","stress","omit") if net(p)<=0]
        if c!=WF:
            issues.extend(p for p in ("older","jan") if net(p)<=0)
        else:
            issues.append("training_only")
        if net("base")<=float(bars["L21","base"]["net_usd"]):
            issues.append("base_net")
        if float(two["median_end"])<=float(win["L21",2]["median_end"]):
            issues.append("two_months")
        if dd>=10:
            issues.append("drawdown")
        if int(b["closed"])<100 or min(int(b["buys"]),int(b["sells"]))<1:
            issues.append("activity")
        if qty<20:
            issues.append("quote_count")
        hits = sum(price(mode,phase)>0 for mode,_,_ in TIMINGS[:4] for phase in ("prior","recent"))
        if hits!=8:
            issues.append("tick_splits")
        if price("both")<=0:
            issues.append("quote_check")
        rows.append(dict(test=k,description=c.description,base_net=net("base"),dd_pct=dd,
                         trades=b["closed"],adds=b["adds"],peak_open=b["peak_open"],
                         risk_peak=b["max_combined_pct"],wide_net=net("wide"),stress_net=net("stress"),
                         older_net=net("older") if c!=WF else None,jan_net=net("jan") if c!=WF else None,
                         without_march=net("omit"),median2=two["median_end"],best2=two["best_end"],
                         losing2=two["losing"],tick_net=price("instant"),arrival250=price("wire250"),
                         arrival500=price("wire500"),arrival1000=price("wire1000"),preflight_net=price("both"),
                         passed=not issues,positive_splits=hits,failed=" ".join(issues),per_day=b["per_day"],
                         decision250=price("check250"),doubled2=two["doubled"],buys=b["buys"],sells=b["sells"],
                         tick_count=qty,prior_net=price("instant","prior"),recent_net=price("instant","recent"),
                         worst2=two["worst_end"],late_net=net("late"),worst_day=b["worst_day_usd"],
                         costs=b["costs_usd"],signals=b["signals"],
                         **{a:v for a,v in pairs[k,2].items() if a not in ("test","months","windows")}))
    save("summary",rows)
    from m1_entry_dashboard import build
    build()
    print("Passed",[r["test"] for r in rows if r["passed"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part",choices=["candles","ticks","report"])
    args = parser.parse_args()
    DOC.mkdir(parents=True,exist_ok=True)
    for job in (candles,ticks,report):
        if args.part is None or args.part==job.__name__:
            job()


if __name__=="__main__":
    main()
