"""Temporary offline exposure study. Neither MT5 settings nor prior rules change."""
import argparse
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_entry as original
from m1_entry_rules import FIXED, WF, apply_schedule, inputs
from m1_adds import AddBook, TIMINGS
from m1_lab import (ROOT, DAY, EXT_START, EXT_END, JULY, TICK_START, END, FINAL, engine,
                    label, read, require, write, history, QuoteClock, COSTS, assert_control,
                    ledger_entries, stamp)
from m1_sizing import replay
from m1_history_extension import load_extension

DOC = ROOT/"docs/research/m1-risk-mt5-2026-12-26"
RISKS = (.5,.75,1.,1.5,2.)
CASES = (FIXED[0],WF)


def save(name,rows):
    require(len(rows)>0,"Missing "+name)
    write(name+".csv",rows,DOC)


def signals(study):
    schedule = {r["month"]:r["test"] for r in read("choices",original.DOC) if r["selected"]=="True"}
    plans,hot = inputs(study)
    return {"L21":plans["L21"],"WF1":apply_schedule(study.f.m,plans,schedule)},hot


def account(c,risk,hot,*,cost=1,clock=None,pre=0,wire=0):
    require(c in CASES and risk in RISKS,"Unknown experiment")
    b = AddBook(c,cost,hot=hot,clock=clock,pre=pre,transport=wire)
    require(b.risk_pct==.5 and b.initial==1000 and b.leverage==500 and
            b.daily_limit==b.slots==10 and not b.partial and not b.trail,"Account assumptions")
    # Change only this private replay instance, including its quote-check shadow copy.
    b.risk_pct = risk
    return b


def run(c,risk,m,plans,hot,start,end,*,spread=.22,ticks=None,**kwargs):
    b = account(c,risk,hot,**kwargs)
    r = replay(b,m,plans,start,end,spread=spread,ticks=ticks)
    trades = b.ledger
    peak,low = b.drawdown_pair
    require(abs(sum(t["usd"] for t in trades)-r["net_usd"])<1e-5 and
            abs((peak-low)*100/peak-r["equity_drawdown_pct"])<1e-6,"Account mismatch")
    require(b.peak_open<=10 and max(Counter(t["opened"]//DAY for t in trades).values(),default=0)<=10
            and r["max_stop_budget_pct"]<=risk+1e-7 and len(set(t["opened"] for t in trades))==len(trades),
            "Limit mismatch")
    require(all(0<t["planned"]<=t["basis"]*risk/100+1e-8 and
                t["opened"]//DAY==t["closed"]//DAY and t["closed"]-t["opened"]<=3600 and
                t["context"]!="opposite" and (not t["added"] or t["min_prior_r"]>=.25-1e-8)
                for t in trades),"Trade check failed")
    return r,b


def windows(case):
    from m1_calendar import EPOCH, _advance
    from datetime import timedelta
    study = engine(load_extension()[0],EXT_END)
    plans,hot = signals(study)
    m = study.f.m
    days = np.unique(m["time"]//DAY).tolist()
    previous = {(int(r["months"]),r["start"]):r for r in read("windows",original.DOC)
                if r["test"]==case.name}
    rows = []
    for risk in RISKS:
        n0 = len(rows)
        for day in days:
            start = EPOCH+timedelta(days=day)
            for months in (1,2):
                stop = _advance(start,months)
                until = (stop-EPOCH).days*DAY
                if until>EXT_END:
                    break
                # Every restart uses the full candle engine, including re-sizing,
                # margin checks and open equity. No scaling of earlier P&L.
                r,b = run(case,risk,m,plans[case.name],hot,day*DAY,until)
                prior = previous[months,start.isoformat()]
                if risk==.5:
                    require(abs(float(prior["end_usd"])-r["balance"])<1e-5 and
                            abs(float(prior["peak_closed_usd"])-b.closed_peak)<1e-5 and
                            prior["end_exclusive"]==stop.isoformat(),"Baseline window mismatch")
                rows.append(dict(test=case.name,risk_pct=risk,months=months,start=str(start),
                                 end_exclusive=str(stop),trades=r["closed"],end_usd=r["balance"],
                                 peak_closed_usd=round(b.closed_peak,6),dd_pct=r["equity_drawdown_pct"],
                                 margin_pct=round(b.peak_usage,6),margin_skips=b.skips["margin"],
                                 volume_skips=b.skips["volume"],finished_double=b.balance>=2000,
                                 touched_double=b.closed_peak>=2000))
        require(len(rows)-n0==399,"Window coverage")
        print(case.name,risk,"completed",len(rows),"restarts",flush=True)
    save("windows-"+case.name,rows)


def measure(case,risk,phase,r,b):
    tr = b.ledger
    balance,first = b.initial,""
    for t in tr:
        balance += t["usd"]
        if not first and balance>=2000:
            first = stamp(t["closed"])
    high,low = b.drawdown_pair
    return dict(test=case.name,risk_pct=risk,phase=phase,
                **{k:r[k] for k in ("days","closed","wins","balance","net_usd","equity_drawdown_pct",
                       "max_stop_budget_pct","lot_min","lot_median","lot_max","worst_day_usd",
                       "spread","signals","cost")},
                first_double=first,dd_from=round(high,6),dd_to=round(low,6),
                buys=r["buy"]["n"],sells=r["sell"]["n"],adds=r["adds"]["n"],
                peak_open=b.peak_open,max_margin_pct=round(b.peak_usage,6),
                max_combined_pct=round(max((t["combined_pct"] for t in tr),default=0),6),
                worst_trade_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
                over_budget=sum(t["realized_pct"]< -risk-1e-7 for t in tr),
                volume_skips=b.skips["volume"],margin_skips=b.skips["margin"],
                costs_usd=round(sum(t["friction"] for t in tr),6))


def candles():
    from m1_quality import january,JAN
    import m1_execution_2025 as earlier
    prev = {(r["test"],r["phase"]):r for r in read("candles",original.DOC)}
    bars = load_extension()[0]
    study = engine(bars,EXT_END)
    plans,hot = signals(study)
    m = study.f.m
    removed = {label(d)//DAY for d in ("2026-03-18","2026-03-19")}
    rows,trades = [],[]
    def batch(c,m,plan,hot,phase,start,end,opts):
        reference = None
        for risk in RISKS:
            result,book = run(c,risk,m,plan,hot,start,end,**opts)
            row = measure(c,risk,phase,result,book)
            pattern = [(t["opened"],t["closed"],t["side"],t["entry"],t["exit"],t["reason"]) for t in book.ledger]
            if risk==.5:
                assert_control(row,prev[c.name,phase])
                reference = pattern
            row.update(same_trades=pattern==reference)
            rows.append(row)
            if phase=="base":
                trades.extend(ledger_entries(c,book,risk_pct=risk))
            print(c.name,risk,phase,row["net_usd"],row["equity_drawdown_pct"],flush=True)
    for c in CASES:
        for phase,options in (*COSTS,("omit",{}),("late",{})):
            plan = plans[c.name]
            if phase=="omit":
                plan = {i:p for i,p in plan.items() if m["time"][i]//DAY not in removed}
            batch(c,m,plan,hot,phase,JULY if phase=="late" else EXT_START,EXT_END,options)
    old,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    for phase,data,a,b in (("older",old,earlier.START,earlier.END),("jan",january(bars),JAN,EXT_START)):
        plans,hot = inputs(data)
        batch(FIXED[0],data.f.m,plans["L21"],hot,phase,a,b,{})
    save("candles",rows)
    save("trades",trades)


def ticks():
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Quote archive changed")
    study = engine(bars,FINAL)
    plans,hot = signals(study)
    prev = {(r["test"],r["phase"],r["timing"]):r for r in read("ticks",original.DOC)}
    clock = QuoteClock(tape)
    rows,trades,orders = [],[],[]
    for c in CASES:
        for risk in RISKS:
            for timing,pre,wire in TIMINGS:
                for phase,start,stop in (("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)):
                    r,b = run(c,risk,study.f.m,plans[c.name],hot,start,stop,
                              clock=clock,pre=pre,wire=wire,ticks=tape)
                    row = measure(c,risk,phase,r,b)
                    if risk==.5:
                        assert_control(row,prev[c.name,phase,timing])
                    exposures = [x["fill_stop_pct"] for x in b.requests if x["status"]=="filled"]
                    require(len(exposures)==r["closed"] and
                            all(x["status"]!="submitted" and x["planned_pct"]<=risk+1e-7 for x in b.requests),
                            "Request or sizing mismatch")
                    row.update(timing=timing,check_ms=pre,transit_ms=wire,prepared=len(b.requests),
                               changed=sum(x["status"]=="quote_changed" for x in b.requests),
                               fill_over=sum(x>risk+1e-7 for x in exposures),
                               peak_fill_risk=round(max(exposures,default=0.),6))
                    rows.append(row)
                    if phase=="all":
                        trades.extend(ledger_entries(c,b,risk_pct=risk,timing=timing))
                        orders.extend(dict(test=c.name,risk_pct=risk,timing=timing,**x) for x in b.requests)
            print("Quotes",c.name,risk,flush=True)
    save("ticks",rows)
    save("tick-trades",trades)
    save("requests",orders)


def flat_target(book):
    # Evaluate after all tickets closing in a minute. With no active tickets,
    # the realized balance is also account equity.
    active,net = Counter(),Counter()
    for t in book.ledger:
        active[t["opened"]] += 1
        active[t["closed"]] -= 1
        net[t["closed"]] += t["usd"]
    balance,opened = 1000.,0
    for minute in sorted(active):
        balance += net[minute]
        opened += active[minute]
        if opened==0 and balance>=2000:
            return stamp(minute),round(balance,6)
    return "",None


def quote_tail(hits):
    """Re-price the part of each target window covered by archived bid / ask quotes."""
    bars,tape,_,_ = history()
    clock = QuoteClock(tape)
    study = engine(bars,EXT_END)
    plans,hot = signals(study)
    m = study.f.m
    rows = []
    for hit in hits:
        start,end = label(hit["start"]),label(hit["end_exclusive"])
        if end<=TICK_START:
            continue
        c = next(c for c in CASES if c.name==hit["test"])
        risk = float(hit["risk_pct"])
        plan = plans[c.name]
        require(start<TICK_START,"Expected a candle prefix")
        _,prefix = run(c,risk,m,plan,hot,start,TICK_START)
        require(not prefix.active,"Positions must be flat at feed change")
        for mode,pre,wire in (("candle",0,0),("instant",0,0),("both",150,250)):
            on_tape = mode!="candle"
            b = account(c,risk,hot,clock=clock if on_tape else None,pre=pre,wire=wire)
            # No trade can cross days. Preserve equity and re-size every tail trade.
            b.initial = b.balance = b.peak = b.closed_peak = prefix.balance
            r = replay(b,m,plan,TICK_START,end,ticks=tape if on_tape else None)
            if not on_tape:
                require(abs(r["balance"]-float(hit["end_usd"]))<1e-6,"Split replay discrepancy")
            key = "2026-12-04 17:49"
            order = next((x for x in b.requests if x["minute"]==key),None)
            rows.append(dict(test=c.name,risk_pct=risk,start=hit["start"],end_exclusive=hit["end_exclusive"],
                mode=mode,dec4_start=round(prefix.balance,6),tail_trades=r["closed"],
                dec4_order=order["status"] if order else "",end_usd=r["balance"],
                finished_double=b.balance>=2000))
    if rows:
        save("target-quotes",rows)


def report():
    from m1_risk_dashboard import build
    bars = {(r["test"],float(r["risk_pct"]),r["phase"]):r for r in read("candles",DOC)}
    prices = {(r["test"],float(r["risk_pct"]),r["timing"],r["phase"]):r for r in read("ticks",DOC)}
    require(len(bars)==60 and len(prices)==180,"Incomplete runs")
    rows,stats,hits = [],[],[]
    for c in CASES:
        history = read("windows-"+c.name,DOC)
        for risk in RISKS:
            name = c.name
            for n,count in ((1,210),(2,189)):
                sample = [r for r in history if float(r["risk_pct"])==risk and int(r["months"])==n]
                require(len(sample)==len({r["start"] for r in sample})==count,"Coverage")
                ends = [float(r["end_usd"]) for r in sample]
                stats.append(dict(test=name,risk_pct=risk,months=n,windows=count,
                    worst=min(ends),median=round(median(ends),6),best=max(ends),
                    losing=sum(x<1000 for x in ends),below_800=sum(x<800 for x in ends),
                    finished_double=sum(r["finished_double"]=="True" for r in sample),
                    touched_double=sum(r["touched_double"]=="True" for r in sample),
                    worst_dd=max(float(r["dd_pct"]) for r in sample)))
                hits.extend(r for r in sample if r["touched_double"]=="True")
            two = stats[-1]
            base = bars[name,risk,"base"]
            stress = bars[name,risk,"stress"]
            instant = prices[name,risk,"instant","all"]
            checked = prices[name,risk,"both","all"]
            rows.append(dict(test=name,risk_pct=risk,base_net=base["net_usd"],dd_pct=base["equity_drawdown_pct"],
                trades=base["closed"],peak_open=base["peak_open"],combined_pct=base["max_combined_pct"],
                margin_pct=base["max_margin_pct"],worst_day=base["worst_day_usd"],worst_trade_pct=base["worst_trade_pct"],
                stress_net=stress["net_usd"],stress_dd=stress["equity_drawdown_pct"],
                wide_net=bars[name,risk,"wide"]["net_usd"],omit_net=bars[name,risk,"omit"]["net_usd"],
                median2=two["median"],worst2=two["worst"],best2=two["best"],losing2=two["losing"],
                doubled2=two["finished_double"],tick_net=instant["net_usd"],preflight_net=checked["net_usd"],
                balance=base["balance"],lot_median=base["lot_median"],touches2=two["touched_double"],
                below800_2=two["below_800"],first_double=base["first_double"]))
    if hits:
        study = engine(load_extension()[0],EXT_END)
        plans,hot = signals(study)
        for row in hits:
            name,risk = row["test"],float(row["risk_pct"])
            case = next(c for c in CASES if c.name==name)
            args = (case,risk,study.f.m,plans[name],hot,label(row["start"]),label(row["end_exclusive"]))
            r,b = run(*args)
            require(abs(r["balance"]-float(row["end_usd"]))<1e-6,"Target reconciliation")
            when,amount = flat_target(b)
            row.update(flat_time=when,flat_usd=amount,wide_end=run(*args,spread=.32)[0]["balance"],
                       stress_end=run(*args,cost=2)[0]["balance"])
        save("target-check",hits)
        quote_tail(hits)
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
