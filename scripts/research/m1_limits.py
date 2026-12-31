"""Offline combined and daily risk tests on archived MT5 data only."""
import argparse
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_exposure as exposure
from m1_exposure import CASES, signals, load_extension, measure, TIMINGS
from m1_limits_rules import LimitBook, POLICIES
from m1_entry_rules import inputs
from m1_lab import (ROOT, DAY, EXT_START, EXT_END, JULY, TICK_START, END, FINAL, engine,
                    label, read, require, write, history, QuoteClock, COSTS, assert_control,
                    ledger_entries, stamp)
from m1_sizing import replay
from m1_calendar import EPOCH, _advance

DOC = ROOT/"docs/research/m1-limits-mt5-2026-12-26"


def save(name,rows):
    require(len(rows)>0,"Missing "+name)
    write(name+".csv",rows,DOC)


def run(c,p,m,plan,hot,a,b,*,spread=.22,ticks=None,**opts):
    book = LimitBook(c,p,hot,**opts)
    r = replay(book,m,plan,a,b,ticks=ticks,spread=spread)
    tr = book.ledger
    hi,lo = book.drawdown_pair
    require(abs(sum(t["usd"] for t in tr)-r["net_usd"])<1e-5 and
            abs(100*(hi-lo)/hi-r["equity_drawdown_pct"])<1e-6,"Replay accounting")
    require(r["max_stop_budget_pct"]<=1.0000001 and book.peak_open<=10 and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            len({t["opened"] for t in tr})==len(tr),"Portfolio limits")
    require(all(t["context"]!="opposite" and t["opened"]//DAY==t["closed"]//DAY and
                t["closed"]-t["opened"]<=3600 and (not t["added"] or t["min_prior_r"]>=.25-1e-8)
                for t in tr),"Entry or exit policy")
    return r,book


def windows(c):
    study = engine(load_extension()[0],EXT_END)
    plans,hot = signals(study)
    m = study.f.m
    days = np.unique(m["time"]//DAY).tolist()
    ref = {(int(r["months"]),r["start"]):r for r in read("windows-"+c.name,exposure.DOC)
           if float(r["risk_pct"])==1}
    output = []
    for p in POLICIES:
        for day in days:
            start = EPOCH+timedelta(days=day)
            for months in (1,2):
                stop = _advance(start,months)
                end = (stop-EPOCH).days*DAY
                if end>EXT_END:
                    break
                r,b = run(c,p,m,plans[c.name],hot,day*DAY,end)
                prior = ref[months,str(start)]
                delta = round(r["balance"]-float(prior["end_usd"]),6)
                if p.name=="Base":
                    require(abs(delta)<1.e-5 and abs(float(prior["dd_pct"])-r["equity_drawdown_pct"])<1e-6,
                            "Restart reference")
                output.append(dict(test=c.name,policy=p.name,months=months,start=str(start),end_exclusive=str(stop),
                              trades=r["closed"],end_usd=r["balance"],dd_pct=r["equity_drawdown_pct"],
                              net_change=delta,closed_peak=round(b.closed_peak,6),
                              peak_open=b.peak_open,margin_pct=round(b.peak_usage,6)))
        print(c.name,p.name,len(output),"restarts",flush=True)
    save("windows-"+c.name,output)


def metrics(c,p,phase,r,b):
    row = measure(c,1.,phase,r,b)
    tr = b.ledger
    daily = Counter()
    opening = {}
    for t in tr:
        d = t["opened"]//DAY
        opening.setdefault(d,t["opening"])
        require(abs(t["opening"]-opening[d])<1e-6,"Daily balance changed")
        daily[d]+=t["usd"]
    total = 1000.
    for d in sorted(daily):
        require(abs(opening[d]-total)<1e-6,"Incorrect session reset")
        total+=daily[d]
    floor = p.daily or 2.
    rates = [100*v/opening[d] for d,v in daily.items()]
    skips = Counter(t["gate"] for t in b.trace) if b.clock else b.skips
    row.update(policy=p.name,worst_day_pct=round(min([0.,*rates]),6),
               worst_intraday_pct=round(b.worst_mark,6),days_below_floor=sum(v< -floor-1e-7 for v in rates),
               days_below_two=sum(v< -2.-1e-7 for v in rates),
               blocked_open=skips["combined"],blocked_day=skips["day_floor"],
               resized=sum(t["reduced"] for t in tr),
               request_peak=round(max((t["request_open_pct"] for t in tr),default=0.),6),
               actual_peak=round(max((t["fill_open_pct"] for t in tr),default=0.),6),
               fill_beyond_open=sum(t["fill_open_pct"]>2.0000001 for t in tr),
               fill_beyond_daily=sum(t["fill_day_pct"]< -floor-1e-7 for t in tr))
    return row


def candles():
    from m1_quality import january,JAN
    import m1_execution_2025 as earlier
    reference = {(r["test"],r["phase"]):r for r in read("candles",exposure.DOC)
                 if float(r["risk_pct"])==1.}
    bars = load_extension()[0]
    study = engine(bars,EXT_END)
    plans,hot = signals(study)
    m = study.f.m
    omitted = {label(d)//DAY for d in ("2026-03-18","2026-03-19")}
    rows,trades = [],[]
    def batch(c,data,plan,active,phase,start,end,opts):
        for p in POLICIES:
            r,b = run(c,p,data,plan,active,start,end,**opts)
            row = metrics(c,p,phase,r,b)
            if p.name=="Base":
                assert_control(row,reference[c.name,phase])
            if phase=="base":
                trades.extend(ledger_entries(c,b,policy=p.name))
                print(c.name,p.name,row["net_usd"],row["equity_drawdown_pct"],
                      row["blocked_open"],row["blocked_day"],row["resized"],flush=True)
            rows.append(row)
    for c in CASES:
        for phase,opts in (*COSTS,("omit",{}),("late",{})):
            plan = plans[c.name]
            if phase=="omit":
                plan = {i:p for i,p in plan.items() if m["time"][i]//DAY not in omitted}
            batch(c,m,plan,hot,phase,JULY if phase=="late" else EXT_START,EXT_END,opts)
    old,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    for phase,data,a,b in (("older",old,earlier.START,earlier.END),("jan",january(bars),JAN,EXT_START)):
        selected,active = inputs(data)
        batch(CASES[0],data.f.m,selected["L21"],active,phase,a,b,{})
    save("candles",rows)
    save("trades",trades)


def ticks():
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Quote archive")
    study = engine(bars,FINAL)
    plans,hot = signals(study)
    clock = QuoteClock(tape)
    ref = {(r["test"],r["phase"],r["timing"]):r for r in read("ticks",exposure.DOC)
           if float(r["risk_pct"])==1.}
    rows,trades,requests = [],[],[]
    for c in CASES:
        for p in POLICIES:
            for timing,pre,wire in TIMINGS:
                for phase,a,z in (("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)):
                    r,b = run(c,p,study.f.m,plans[c.name],hot,a,z,ticks=tape,clock=clock,pre=pre,wire=wire)
                    row = metrics(c,p,phase,r,b)
                    if p.name=="Base":
                        assert_control(row,ref[c.name,phase,timing])
                    require(sum(t["status"]=="filled" for t in b.requests)==r["closed"] and
                            all(t["status"]!="submitted" for t in b.requests),"Quote fill mismatch")
                    row.update(timing=timing,check_ms=pre,transit_ms=wire,prepared=len(b.requests),
                               changed=sum(t["status"]=="quote_changed" for t in b.requests))
                    rows.append(row)
                    if phase=="all":
                        trades.extend(ledger_entries(c,b,policy=p.name,timing=timing))
                        requests.extend(dict(test=c.name,policy=p.name,timing=timing,**x) for x in b.requests)
            print("Quotes",c.name,p.name,flush=True)
    save("ticks",rows)
    save("tick-trades",trades)
    save("requests",requests)


def report():
    from m1_limits_dashboard import build
    bars = {(r["test"],r["policy"],r["phase"]):r for r in read("candles",DOC)}
    ticks = {(r["test"],r["policy"],r["phase"],r["timing"]):r for r in read("ticks",DOC)}
    require(len(bars)==72 and len(ticks)==216,"Run count mismatch")
    rows,stats = [],[]
    for c in CASES:
        windows = read("windows-"+c.name,DOC)
        for p in POLICIES:
            for n,count in ((1,210),(2,189)):
                sample = [r for r in windows if r["policy"]==p.name and int(r["months"])==n]
                require(len(sample)==len({r["start"] for r in sample})==count,"Window count")
                ends = [float(r["end_usd"]) for r in sample]
                delta = [float(r["net_change"]) for r in sample]
                stats.append(dict(test=c.name,policy=p.name,months=n,windows=count,
                                 worst=min(ends),median=round(median(ends),6),best=max(ends),
                                 losing=sum(v<1000 for v in ends),doubled=sum(v>=2000 for v in ends),
                                 peak_closed=max(float(r["closed_peak"]) for r in sample),
                                 ahead=sum(v>0 for v in delta),behind=sum(v<0 for v in delta),
                                 typical_change=round(median(delta),6),
                                 worst_dd=max(float(r["dd_pct"]) for r in sample)))
            two = stats[-1]
            name,k = c.name,p.name
            base = bars[name,k,"base"]
            stress = bars[name,k,"stress"]
            instant = ticks[name,k,"all","instant"]
            checked = ticks[name,k,"all","both"]
            rows.append(dict(test=name,policy=k,base_net=base["net_usd"],dd_pct=base["equity_drawdown_pct"],
                trades=base["closed"],peak_open=base["peak_open"],combined_pct=base["request_peak"],
                margin_pct=base["max_margin_pct"],worst_day=base["worst_day_usd"],
                **{key:base[key] for key in ("worst_day_pct","worst_trade_pct","blocked_open","blocked_day",
                   "resized","days_below_floor","days_below_two","buys","sells","adds","costs_usd")},
                stress_net=stress["net_usd"],stress_dd=stress["equity_drawdown_pct"],
                wide_net=bars[name,k,"wide"]["net_usd"],omit_net=bars[name,k,"omit"]["net_usd"],
                late_net=bars[name,k,"late"]["net_usd"],
                median2=two["median"],worst2=two["worst"],best2=two["best"],losing2=two["losing"],
                doubled2=two["doubled"],tick_net=instant["net_usd"],preflight_net=checked["net_usd"],
                tick_trades=instant["closed"],checked_trades=checked["closed"],
                tick_worst_day_pct=instant["worst_day_pct"],checked_worst_day_pct=checked["worst_day_pct"]))
    save("window-summary",stats)
    save("summary",rows)
    build()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part",choices=("candles","ticks","windows","report"))
    args = parser.parse_args()
    DOC.mkdir(parents=True,exist_ok=True)
    for job in (candles,ticks,windows,report):
        if args.part is None or args.part==job.__name__:
            if job==windows:
                for c in CASES:
                    windows(c)
            else:
                job()


if __name__=="__main__":
    main()
