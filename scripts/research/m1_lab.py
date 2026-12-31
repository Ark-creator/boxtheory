"""MT5-only comparison. Run without arguments for the complete offline study."""
import argparse
import csv
import json
import sys
from collections import Counter
from functools import partial
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_execution_data import (ROOT, DOC as PREVIOUS, EXT_START, EXT_END, TICK_START, END,
                               FINAL, DAY, history, label)
from m1_execution_study import (QuoteClock, DELAYS, check_windows, summarize, engine, run,
                                require, stamp, write)
from m1_lab_rules import MODELS, LabBook, compose

DOC = ROOT/"docs/research/m1-lab-mt5-2026-12-26"
JULY, NOV = label("2026-07-01"),label("2026-11-01")
COSTS = (("base",{}),("wide",dict(spread=.32)),("stress",dict(cost=2)))


def read(name,folder=DOC):
    with (folder/(name+".csv")).open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def save(name,rows):
    require(len(rows)>0,name)
    write(name+".csv",rows,DOC)


def measure(case,study,plans,factory,tag,start,end,offset=None,**opts):
    r,book = run(case,study.f.m,plans[case.name],start,end,
                 book_type=factory,delay=(offset or 0)/1000,**opts)
    row = summarize(case,tag,offset,r,book)
    trades = book.ledger
    days = Counter(t["opened"]//DAY for t in trades)
    require(len({t["opened"] for t in trades})==len(trades), "Repeated entry minute")
    require(all(5*3600 <= t["opened"]%DAY < 19*3600 and t["closed"]%DAY <= 19.5*3600
                for t in trades), "Hours violated")
    require(all(t["period"]!=5 or t["added"] for t in trades), "Unaccompanied L24 signal")
    if case.add_r:
        require(all(t["context"]=="same" and t["min_prior_r"]+1e-8>=case.add_r
                    for t in trades if t["added"]), "Added without cushion")
    row.update(signals=len(trades)+sum(book.skips.values()), peak_daily=max(days.values(),default=0),
               adds=sum(t["added"] for t in trades),
               opposite=sum(t["context"]=="opposite" for t in trades), trailing_exits=book.trailing_exits,
               largest_lots=max((t["lots"] for t in trades), default=0.),
               mean_net=round(r["net_usd"]/len(trades),6) if trades else None)
    return row,book


def dev():
    # Truncate every frame before producing the development signals.
    from m1_history_extension import load_extension
    study = engine(load_extension()[0],JULY)
    plans, hot = compose(study)
    rows = []
    for case in MODELS:
        r,_ = measure(case,study,plans,partial(LabBook,hot=hot),"dev",EXT_START,JULY)
        eligible = case.family!="Control" and r["closed"]>=40 and min(r["buys"],r["sells"])>0
        score = round(r["net_usd"]-10*r["equity_drawdown_pct"],6)
        rows.append(dict(**r,eligible=eligible,score=score))
    pick = max((t for t in rows if t["eligible"]),key=lambda t:t["score"])
    for r in rows:
        r["selected"] = r is pick
    save("development",rows)
    print("Development selection", pick["test"], pick["net_usd"],pick["equity_drawdown_pct"],
          pick["score"],flush=True)


def older():
    import m1_execution_2025 as old
    study,_,_,meta = old.history(np.load(old.CACHE,allow_pickle=False))
    plans,hot = compose(study)
    # Verify all new signals at both extremes of the uncertain H4 close.
    bars = study.f.bars
    affected = np.flatnonzero(bars["H4"]["time"]==label("2025-11-28")+8*3600)
    require(len(affected)==1, "H4 sensitivity interval")
    for value in meta["h4_close_bounds"]:
        h4 = bars["H4"].copy()
        h4["close"][affected[0]] = value
        other = engine(dict(bars,H4=h4),old.END)
        require(compose(other)==(plans,hot), "Earlier strategy depends on uncertain H4 close")
    rows = []
    controls = {(r["test"],r["phase"]):r for r in read("results",PREVIOUS/"older")}
    for case in MODELS:
        for phase,options in COSTS:
            r,_ = measure(case,study,plans,partial(LabBook,hot=hot),phase,old.START,old.END,**options)
            require(r["days"]==80,"2025 coverage")
            if (case.name,phase) in controls:
                assert_control(r,controls[case.name,phase])
            rows.append(r)
    save("older",rows)
    print("Earlier runs",len(rows),flush=True)


def assert_control(row,prior):
    for k in ("days","closed","net_usd","equity_drawdown_pct","buys","sells","costs_usd"):
        require(abs(float(row[k])-float(prior[k]))<1e-6,f"Changed control {row['test']} {k}")


def ledger_entries(case,book,**keys):
    for t in book.ledger:
        yield dict(test=case.name,**keys,
                   **dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))


def ticks():
    bars,tape,coverage,meta = history()
    require(len(coverage)==15 and len(tape)==6416280,"Quote archive")
    save("coverage",coverage)
    study = engine(bars,FINAL)
    plans, hot = compose(study)
    factory = partial(LabBook,hot=hot,clock=QuoteClock(tape))
    controls = {(r["test"],r["phase"],int(r["delay_ms"]),int(r["cost_multiplier"])):r
                for r in read("ticks",PREVIOUS)}
    rows, ledger, signals = [], [], []
    experiments = [("prior",TICK_START,END,8),("recent",END,FINAL,7),("all",TICK_START,FINAL,15)]
    for case in MODELS:
        for phase,start,stop,days in experiments:
            for cost in (1,2):
                for delay in DELAYS:
                    r,book = measure(case,study,plans,factory,phase,start,stop,delay,
                                     ticks=tape,cost=cost)
                    require(r["days"]==days,"Tick sessions")
                    if case.family=="Control":
                        assert_control(r,controls[case.name,phase,delay,cost])
                    rows.append(r)
                    if phase=="all" and cost==1:
                        ledger.extend(ledger_entries(case,book,offset_ms=delay))
                        c = Counter(t["decision"] for t in book.trace)
                        signals.extend(dict(test=case.name,delay_ms=delay,reason=k,count=v)
                                       for k,v in sorted(c.items()))
    save("ticks",rows)
    save("tick-trades",ledger)
    save("tick-decisions",signals)
    print("Quote runs",len(rows),flush=True)


def candles():
    from m1_history_extension import load_extension
    study = engine(load_extension()[0],EXT_END)
    m = study.f.m
    plans,hot = compose(study)
    factory = partial(LabBook,hot=hot)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==231,"Incomplete candle history")
    development = {r["test"]:r for r in read("development")}
    controls = {(r["test"],r["phase"]):r for r in read("candles",PREVIOUS)}
    rows,details,summary,audits,ledger,activity = [],[],[],[],[],[]
    segments = [("dev",EXT_START,JULY,{}), ("validation",JULY,NOV,{}),
                ("final",NOV,EXT_END,{})] + [(k,EXT_START,EXT_END,v) for k,v in COSTS]
    for case in MODELS:
        for phase,start,end,options in segments:
            r,book = measure(case,study,plans,factory,phase,start,end,**options)
            if phase=="dev":
                assert_control(r,development[case.name])
            if case.family=="Control" and (case.name,phase) in controls:
                assert_control(r,controls[case.name,phase])
            rows.append(r)
            if phase!="base":
                continue
            require(not r["volume_skips"] and not r["margin_skips"],"Window sizing depends on path")
            ledger.extend(ledger_entries(case,book))
            for first,last in ((5,9),(9,14),(14,19)):
                group = [t for t in book.ledger if first<=t["opened"]%DAY//3600<last]
                activity.append(dict(test=case.name,start_hour=first,end_hour=last,trades=len(group),
                                     buys=sum(t["side"]==1 for t in group),
                                     sells=sum(t["side"]==-1 for t in group),
                                     net_usd=round(sum(t["usd"] for t in group),6),
                                     costs=round(sum(t["friction"] for t in group),6)))
            check_windows(case,m,plans[case.name],days,book,phase,.22,details,summary,audits,
                          book_type=factory)
    save("candles",rows)
    save("windows",details)
    save("window-summary",summary)
    save("window-audit",audits)
    save("trades",ledger)
    save("sessions",activity)
    print("Candle runs",len(rows),"calendar restarts",len(details),flush=True)


def report():
    bars = {(r["test"],r["phase"]):r for r in read("candles")}
    before = {(r["test"],r["phase"]):r for r in read("older")}
    quotes = {(r["test"],r["phase"],int(r["delay_ms"]),int(r["cost_multiplier"])):r
              for r in read("ticks")}
    windows = {(r["test"],int(r["months"])):r for r in read("window-summary")}
    require((len(bars),len(before),len(quotes),len(windows))==(204,102,816,68),"Missing scenarios")
    table = []
    for case in MODELS:
        name = case.name
        def net(phase):
            return float(bars[name,phase]["net_usd"])
        def tick(delay,phase="all",cost=1):
            return float(quotes[name,phase,delay,cost]["net_usd"])
        base, two = bars[name,"base"], windows[name,2]
        older_net = float(before[name,"base"]["net_usd"])
        split = [tick(d,k) for d in DELAYS for k in ("prior","recent")]
        reasons = []
        if net("base")<=float(bars["E06","base"]["net_usd"]):
            reasons.append("base_net")
        if float(base["equity_drawdown_pct"])>=10:
            reasons.append("drawdown")
        if int(base["closed"])<100 or not min(int(base["buys"]),int(base["sells"])):
            reasons.append("trades")
        if float(two["median_end"])<=1000:
            reasons.append("median")
        reasons.extend(k for k in ("dev","validation","final","wide","stress") if net(k)<=0)
        if older_net<=0:
            reasons.append("older")
        if min(split)<=0:
            reasons.append("ticks")
        table.append(dict(test=name,family=case.family,description=case.description,dev_net=net("dev"),
                          validation_net=net("validation"),final_net=net("final"),base_net=net("base"),
                          dd_pct=base["equity_drawdown_pct"],trades=base["closed"],per_day=base["per_day"],
                          buys=base["buys"],sells=base["sells"],peak_open=base["peak_open"],
                          wide_net=net("wide"),stress_net=net("stress"),older_net=older_net,
                          **{f"tick{d}":tick(d) for d in DELAYS},
                          prior0=tick(0,"prior"),recent0=tick(0,"recent"),median2=two["median_end"],
                          best2=two["best_end"],losing2=two["losing"],doubled2=two["doubled"],
                          passed=not reasons,failures=" ".join(reasons),
                          positive_splits=sum(v>0 for v in split),tick_stress0=tick(0,cost=2),
                          tick_trades=quotes[name,"all",0,1]["closed"],
                          worst_trade_pct=base["worst_trade_pct"],gross_risk_pct=base["max_combined_pct"],
                          adds=base["adds"],cost_usd=base["costs_usd"]))
    save("summary",table)
    from m1_lab_dashboard import build
    build()
    print("Qualified:",[r["test"] for r in table if r["passed"]],flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = (dev,candles,older,ticks,report)
    parser.add_argument("--part",choices=[task.__name__ for task in tasks])
    part = parser.parse_args().part
    DOC.mkdir(exist_ok=True,parents=True)
    for task in tasks:
        if not part or task.__name__==part:
            task()


if __name__ == "__main__":
    main()
