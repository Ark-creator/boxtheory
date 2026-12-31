"""Repeated position controls and fill-delay checks. MT5 data, offline only."""
import argparse
import sys
from collections import Counter
from functools import partial
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_adds_rules import POLICIES, AddBook
from m1_lab import (ROOT, DAY, EXT_START, EXT_END, TICK_START, END, FINAL,
                    engine, label, measure, read, require, write, history, QuoteClock, stamp,
                    COSTS, assert_control, check_windows, ledger_entries)
from m1_execution_study import selections

DOC = ROOT/"docs/research/m1-adds-mt5-2026-12-26"
TIMINGS = (("instant",0,0),("wire250",0,250),("wire500",0,500),("wire1000",0,1000),
           ("both",150,250),("check250",250,0))


def save(name,rows):
    require(len(rows)>0,"Missing "+name)
    write(name+".csv",rows,DOC)


def inputs(study):
    plans,hot = selections(study)
    require(plans["Momentum09"]==plans["E06"],"Signal mismatch")
    return {c.name:plans["E06"] for c in POLICIES},hot


def replay(case,study,plans,factory,phase,start,end,**options):
    r,b = measure(case,study,plans,factory,phase,start,end,**options)
    require(b.peak_open<=case.capacity and b.daily_limit==10, "Concurrency vs daily limit")
    require(r["peak_daily"]<=10 and r["max_stop_budget_pct"]<=.5000001, "Daily or stop budget")
    require(r["opposite"]==0, "Unexpected hedge")
    return r,b


def ticks():
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Tick archive")
    clock = QuoteClock(tape)
    study = engine(bars,FINAL)
    plans,hot = inputs(study)
    prev = {(r["test"],r["phase"]):r for r in read("ticks")
            if r["delay_ms"]=="0" and r["cost_multiplier"]=="1"}
    original = read("tick-trades")
    phases = [("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)]
    rows,orders,trades = [],[],[]
    for c in POLICIES:
        for mode,pre,wire in TIMINGS:
            factory = partial(AddBook,hot=hot,clock=clock,pre=pre,transport=wire)
            for phase,a,b in phases:
                r,book = replay(c,study,plans,factory,phase,a,b,offset=0,ticks=tape)
                if mode=="instant" and (c.name,phase) in prev:
                    assert_control(r,prev[c.name,phase])
                    if phase=="all":
                        prior = [t for t in original if t["test"]==c.name and t["offset_ms"]=="0"]
                        for t,old in zip(ledger_entries(c,book),prior,strict=True):
                            require(all(t[k]==old[k] for k in ("opened","closed","reason"))
                                    and all(abs(t[k]-float(old[k]))<1e-7 for k in
                                            ("side","entry","exit","sl","tp","lots","usd","planned")),
                                    "Immediate ledger mismatch")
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
    save("ticks",rows)
    save("requests",orders)
    save("tick-trades",trades)
    print("Tick replays",len(rows),"order requests",len(orders),"fills",len(trades))


def candles():
    import m1_execution_2025 as earlier
    from m1_quality import january,JAN
    from m1_history_extension import load_extension
    bars,_ = load_extension()
    study,jan = engine(bars,EXT_END),january(bars)
    old,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    prior = {(r["test"],r["phase"]):r for r in read("candles")}
    older = {(r["test"],r["phase"]):r for r in read("older")}
    plans,hot = inputs(study)
    jplans,jhot = inputs(jan)
    oplans,ohot = inputs(old)
    days = np.unique(study.f.m["time"]//DAY).tolist()
    excluded = [label(day)//DAY for day in ("2026-03-18","2026-03-19")]
    trim = {k:{i:p for i,p in v.items() if study.f.m["time"][i]//DAY not in excluded}
            for k,v in plans.items()}
    factory = partial(AddBook,hot=hot)
    rows,windows,stats,checks,trades,monthly = [],[],[],[],[],[]
    for case in POLICIES:
        for phase,cost in COSTS:
            r,book = replay(case,study,plans,factory,phase,EXT_START,EXT_END,**cost)
            if (case.name,phase) in prior:
                assert_control(r,prior[case.name,phase])
            rows.append(r)
            if phase!="base":
                continue
            require(r["days"]==231 and not r["volume_skips"] and not r["margin_skips"],"Restart assumptions")
            check_windows(case,study.f.m,plans[case.name],days,book,phase,.22,windows,stats,checks,
                          book_type=factory)
            trades.extend(ledger_entries(case,book))
            # A separate account each month would not sum to continuous P&L.
            months = Counter({f"2026-{n:02}":0. for n in range(2,13)})
            for t in book.ledger:
                months[stamp(t["closed"])[:7]]+=t["usd"]
            monthly.extend(dict(test=case.name,month=k,net=round(v,6)) for k,v in months.items())
        for phase,data,source,book_type,start,end,count in [
                ("omit",study,trim,factory,EXT_START,EXT_END,231),
                ("jan",jan,jplans,partial(AddBook,hot=jhot),JAN,EXT_START,17),
                ("older",old,oplans,partial(AddBook,hot=ohot),earlier.START,earlier.END,80)]:
            r,_ = replay(case,data,source,book_type,phase,start,end)
            if phase=="older" and (case.name,"base") in older:
                assert_control(r,older[case.name,"base"])
            require(r["days"]==count,"Session count mismatch")
            rows.append(r)
    for name,result in [("candles",rows),("windows",windows),("window-summary",stats),
                        ("window-audit",checks),("trades",trades),("monthly",monthly)]:
        save(name,result)
    print("Candle runs",len(rows),"window restarts",len(windows))


def report():
    bars = {(r["test"],r["phase"]):r for r in read("candles",DOC)}
    tick = {(r["test"],r["phase"],r["timing"]):r for r in read("ticks",DOC)}
    win = {(r["test"],int(r["months"])):r for r in read("window-summary",DOC)}
    require((len(bars),len(tick),len(win))==(84,252,28),"Incomplete runs")
    ref = bars["L21","base"]
    rows = []
    for c in POLICIES:
        k = c.name
        def net(phase):
            return float(bars[k,phase]["net_usd"])
        def price(mode,phase="all"):
            return float(tick[k,phase,mode]["net_usd"])
        b,two = bars[k,"base"],win[k,2]
        dd,exposure = float(b["equity_drawdown_pct"]),float(b["max_combined_pct"])
        issues = [phase for phase in ("base","wide","stress","older","jan","omit") if net(phase)<=0]
        if dd>=min(10.,float(ref["equity_drawdown_pct"])):
            issues.append("drawdown")
        if exposure>=float(ref["max_combined_pct"]):
            issues.append("exposure")
        if float(two["median_end"])<=1000:
            issues.append("two_months")
        hits = sum(price(mode,phase)>0 for mode,_,_ in TIMINGS[:4] for phase in ("prior","recent"))
        if hits!=8:
            issues.append("tick_splits")
        if price("both")<=0:
            issues.append("quote_check")
        rows.append(dict(test=k,description=c.description,base_net=net("base"),dd_pct=dd,
                         trades=b["closed"],adds=b["adds"],peak_open=b["peak_open"],risk_peak=exposure,
                         wide_net=net("wide"),stress_net=net("stress"),older_net=net("older"),
                         jan_net=net("jan"),without_march=net("omit"),median2=two["median_end"],
                         best2=two["best_end"],losing2=two["losing"],tick_net=price("instant"),
                         arrival250=price("wire250"),arrival500=price("wire500"),
                         arrival1000=price("wire1000"),preflight_net=price("both"),passed=not issues,
                         positive_splits=hits,failed=" ".join(issues),per_day=b["per_day"],
                         decision250=price("check250"),doubled2=two["doubled"]))
    save("summary",rows)
    from m1_adds_dashboard import build
    build()
    print("Passing alternatives",[r["test"] for r in rows if r["passed"] and r["test"].startswith("A")])


def observed(folder):
    """Replay a separate verified demo archive, never place trades or touch study results."""
    from tempfile import mkdtemp
    from m1_execution_data import demo
    bars,tape,coverage,start,end = demo(folder)
    clock = QuoteClock(tape)
    study = engine(bars,end)
    plans,hot = inputs(study)
    folder = Path(mkdtemp(prefix="m1-adds-demo-",dir=ROOT/"storage/app/private/signal-research"))
    rows,orders,trades = [],[],[]
    for c in POLICIES:
        for mode,pre,wire in TIMINGS:
            factory = partial(AddBook,hot=hot,clock=clock,pre=pre,transport=wire)
            r,b = replay(c,study,plans,factory,"demo_quotes",start,end,offset=0,ticks=tape)
            rows.append(dict(**r,timing=mode,check_ms=pre,wire_ms=wire))
            orders.extend(dict(test=c.name,timing=mode,**x) for x in b.requests)
            trades.extend(ledger_entries(c,b,timing=mode))
    for name,items in (("coverage",coverage),("ticks",rows),("requests",orders),("tick-trades",trades)):
        if items:
            write(name+".csv",items,folder)
    print(folder)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--part",choices=["candles","ticks","report"])
    opts.add_argument("--demo",type=Path,help="Verified completed demo capture folder")
    args = parser.parse_args()
    if args.demo:
        observed(args.demo)
        return
    DOC.mkdir(parents=True,exist_ok=True)
    for job in (candles,ticks,report):
        if args.part is None or args.part==job.__name__:
            job()


if __name__=="__main__":
    main()
