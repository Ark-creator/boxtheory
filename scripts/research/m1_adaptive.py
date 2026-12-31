"""Ten offline adaptive trials, a historical reference and a separate demo replay."""
import argparse
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_exposure as risk
from m1_adaptive_signals import classify
from m1_adaptive_rules import EXPERIMENTS, AdaptiveBook, ClosedATR
from m1_entry_rules import inputs
from m1_sizing import replay
from m1_lab import (ROOT, DAY, EXT_START, EXT_END, JULY, TICK_START, END, FINAL, engine,
                    label, read, require, write, history, QuoteClock, COSTS, assert_control,
                    ledger_entries, stamp)

DOC = ROOT/"docs/research/m1-adaptive-mt5-2026-12-26"
TIMES = (("instant",0,0,0),("wire250",0,250,0),("check150",150,0,0),
         ("both",150,250,0),("second",150,250,150))
CASES = risk.CASES


def save(name,rows,folder=DOC):
    require(len(rows)>0,name)
    write(name+".csv",rows,folder)


def variants(study,base):
    confirmed,retest,strong,hot = classify(study,base)
    return dict(original=base,confirmed=confirmed,retest=retest),strong,hot,ClosedATR(study.f.m)


def weekly(trades,days):
    weeks,paid = {},Counter()
    for d in days:
        day = date.fromisoformat(stamp(int(d)*DAY)[:10])
        year,wk,_ = day.isocalendar()
        key = f"{year}-W{wk:02}"
        weeks.setdefault(key,[]).append(int(d))
    for t in trades:
        paid[t["closed"]//DAY] += t["usd"]
    balance,out = 1000.,[]
    for key,dates in weeks.items():
        net = sum(paid[d] for d in dates)
        out.append(dict(week=key,first=stamp(dates[0]*DAY)[:10],last=stamp(dates[-1]*DAY)[:10],
                        sessions=len(dates),net=round(net,6),return_pct=round(100*net/balance,6),
                        balance=round(balance+net,6)))
        balance += net
    require(abs(balance-1000.-sum(t["usd"] for t in trades))<1e-5,"Weekly mismatch")
    return out


def simulate(c,e,m,data,phase,start,end,*,spread=.22,tape=None,cost=1,**opts):
    plans,strong,hot,atr = data
    b = AdaptiveBook(c,e,hot,strong,atr,cost=cost,**opts)
    r = replay(b,m,plans[e.signal],start,end,spread=spread,ticks=tape)
    tr = b.ledger
    require(b.peak_open<=10 and max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            len({t["opened"] for t in tr})==len(tr) and r["max_stop_budget_pct"]<=2.0000001,
            "Position or risk policy")
    require(all(t["context"]!="opposite" and t["opened"]//DAY==t["closed"]//DAY and
                t["closed"]-t["opened"]<=3600 and (not t["added"] or t["min_prior_r"]>=.25-1e-8)
                and t["side"]*(t["sl"]-t["original_sl"])>=-1e-8 and
                t["planned"]<=t["tier"]*t["basis"]/100+1e-8 for t in tr),"Entry or exit check")
    require(abs(sum(t["usd"] for t in tr)-r["net_usd"])<1e-5,"Reconciliation")
    row = risk.measure(c,2.,phase,r,b)
    # Recount overruns at the individual request budget, not the 2% ceiling.
    row.pop("risk_pct")
    daily = Counter()
    starts = {}
    for t in tr:
        day = t["closed"]//DAY
        starts.setdefault(day,t["day_open"])
        require(abs(starts[day]-t["day_open"])<1e-6,"Session reset")
        daily[day] += t["usd"]
    lo,hi = m["time"].searchsorted([start,end])
    days = np.unique(m["time"][lo:hi]//DAY)
    weeks = weekly(tr,days)
    vals = [t["net"] for t in weeks]
    skips = Counter(t["gate"] for t in b.trace) if b.clock else b.skips
    row.update(code=e.code,description=e.description,
             over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in tr),
             peak_budget=round(max((t["portfolio_pct"] for t in tr),default=0.),6),
             peak_fill=round(max((t["actual_open_pct"] for t in tr),default=0.),6),
             blocked_open=skips["combined"],blocked_day=skips["day_floor"],
             worst_day_pct=round(min([0.,*[100*v/starts[d] for d,v in daily.items()]]),6),
             days_over_three=sum(v< -.03*starts[d]-1e-8 for d,v in daily.items()),
             positive_weeks=sum(v>0 for v in vals),negative_weeks=sum(v<0 for v in vals),
             flat_weeks=vals.count(0),week_count=len(vals),median_week_usd=round(median(vals),6),
             worst_week_usd=min(vals),median_week_pct=round(median(t["return_pct"] for t in weeks),6),
             trail_updates=b.trail_updates,trail_exits=b.trailing_exits,
             strong_entries=sum(t["strong"] for t in tr),
             risk2=sum(t["tier"]==2 for t in tr),risk1=sum(t["tier"]==1 for t in tr),
             risk075=sum(t["tier"]==.75 for t in tr),risk050=sum(t["tier"]==.5 for t in tr),
             buy_breakouts=sum(t["period"]==1 and t["side"]==1 for t in tr),
             breakout_buy_net=round(sum(t["usd"] for t in tr if t["period"]==1 and t["side"]==1),6))
    return row,b,weeks


def candles():
    from m1_quality import january,JAN
    import m1_execution_2025 as earlier
    prev = {(r["test"],r["phase"]):r for r in read("candles",risk.DOC) if float(r["risk_pct"])==2}
    bars = risk.load_extension()[0]
    study,dev = engine(bars,EXT_END),engine(bars,JULY)
    plans,_ = risk.signals(study)
    dplans,_ = risk.signals(dev)
    rows,trades,weeks,picks = [],[],[],[]
    excluded = {label(d)//DAY for d in ("2026-03-18","2026-03-19")}
    for c in CASES:
        develop = variants(dev,dplans[c.name])
        data = variants(study,plans[c.name])
        m = study.f.m
        for mode,selected in data[0].items():
            require({i:p for i,p in selected.items() if m["time"][i]<JULY}==develop[0][mode],
                    "Later candles changed decisions")
        for pos in (1,2):
            require({t for t in data[pos] if t<JULY}==develop[pos],"Later candles changed flags")
        training = []
        for e in EXPERIMENTS:
            r,_,_ = simulate(c,e,dev.f.m,develop,"early",EXT_START,JULY)
            rows.append(r)
            if e.code!="Base" and r["closed"]>=60 and r["net_usd"]>0 and r["equity_drawdown_pct"]<20:
                training.append(r)
        chosen = max(training,key=lambda r:(r["median_week_pct"],r["net_usd"]),default=None)
        picks.append(dict(test=c.name,eligible=len(training),selected=chosen["code"] if chosen else "none"))
        print("Early selection",picks[-1],flush=True)
        trim = ({name:{i:p for i,p in group.items() if m["time"][i]//DAY not in excluded}
                for name,group in data[0].items()},*data[1:])
        for e in EXPERIMENTS:
            for phase,opts in (*COSTS,("omit",{}),("late",{})):
                r,b,w = simulate(c,e,m,trim if phase=="omit" else data,phase,
                                 JULY if phase=="late" else EXT_START,EXT_END,**opts)
                if e.code=="Base":
                    assert_control(r,prev[c.name,phase])
                rows.append(r)
                if phase=="base":
                    require(r["days"]==231,"Coverage")
                    trades.extend(ledger_entries(c,b,code=e.code))
                    weeks.extend(dict(test=c.name,code=e.code,**x) for x in w)
                    print(c.name,e.code,r["net_usd"],r["equity_drawdown_pct"],r["positive_weeks"],flush=True)
    old,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    for phase,st,a,z in (("older",old,earlier.START,earlier.END),("jan",january(bars),JAN,EXT_START)):
        earlier_data = variants(st,inputs(st)[0]["L21"])
        for e in EXPERIMENTS:
            r,_,_ = simulate(CASES[0],e,st.f.m,earlier_data,phase,a,z)
            if e.code=="Base":
                assert_control(r,prev["L21",phase])
            rows.append(r)
    save("candles",rows)
    save("trades",trades)
    save("weekly",weeks)
    save("selection",picks)


def quote_runs(study,tape,plans,scenarios,folder=DOC,selected=None):
    ref = {(r["test"],r["phase"],r["timing"]):r for r in read("ticks",risk.DOC)
           if float(r["risk_pct"])==2}
    clock = QuoteClock(tape)
    rows,trades,requests = [],[],[]
    for c in CASES:
        data = variants(study,plans[c.name])
        for e in EXPERIMENTS:
            if selected is not None and e.code not in selected[c.name]:
                continue
            for timing,pre,wire,extra in TIMES:
                for phase,a,z in scenarios:
                    row,b,_ = simulate(c,e,study.f.m,data,phase,a,z,tape=tape,clock=clock,
                                       pre=pre,wire=wire,extra=extra)
                    if e.code=="Base" and (c.name,phase,timing) in ref:
                        assert_control(row,ref[c.name,phase,timing])
                    require(sum(q["status"]=="filled" for q in b.requests)==row["closed"]
                            and all(q["status"]!="submitted" for q in b.requests),"Unresolved order")
                    row.update(timing=timing,check_ms=pre,transit_ms=wire,recheck_ms=extra,
                               prepared=len(b.requests),changed=sum(q["status"]=="quote_changed" for q in b.requests),
                               requoted=sum(q["refresh"] for q in b.requests),
                               refresh_fills=sum(t["refreshed"] for t in b.ledger),
                               outside=sum(t["gate"]=="outside_tolerance" for t in b.trace))
                    rows.append(row)
                    if phase in ("all","fresh"):
                        trades.extend(ledger_entries(c,b,code=e.code,timing=timing))
                        requests.extend(dict(test=c.name,code=e.code,timing=timing,**x) for x in b.requests)
            print("Quote replay",c.name,e.code,flush=True)
    for file,records in (("ticks",rows),("tick-trades",trades),("requests",requests)):
        if records:
            save(file,records,folder)


def ticks():
    bars,tape,coverage,_ = history()
    require(len(coverage)==15 and len(tape)==6416280,"Tick archive changed")
    study = engine(bars,FINAL)
    plans,_ = risk.signals(study)
    quote_runs(study,tape,plans,[("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)])


def report():
    from m1_adaptive_dashboard import build
    records = {(r["test"],r["code"],r["phase"]):r for r in read("candles",DOC)}
    quotes = {(r["test"],r["code"],r["phase"],r["timing"]):r for r in read("ticks",DOC)}
    require((len(records),len(quotes))==(154,330),"Missing tests")
    picks = {r["test"]:r["selected"] for r in read("selection",DOC)}
    table = []
    for c in CASES:
        name = c.name
        for e in EXPERIMENTS:
            key = e.code
            base,stress = records[name,key,"base"],records[name,key,"stress"]
            def net(tag):
                return float(records[name,key,tag]["net_usd"])
            def tick(timing,phase="all"):
                return float(quotes[name,key,phase,timing]["net_usd"])
            checked = quotes[name,key,"all","both"]
            fail = [p for p in ("base","wide","stress","omit","late") if net(p)<=0]
            if max(float(r["equity_drawdown_pct"]) for r in (base,stress))>=20:
                fail.append("drawdown")
            if int(base["positive_weeks"])<=int(base["negative_weeks"]) or (
                    int(base["positive_weeks"])<int(records[name,"Base","base"]["positive_weeks"])):
                fail.append("weeks")
            fail.extend(mode for mode,_,_,_ in TIMES if tick(mode)<=0)
            if int(checked["closed"])<20:
                fail.append("few_fills")
            fail.extend(phase for phase in ("prior","recent") if tick("both",phase)<=0)
            table.append(dict(test=name,code=key,description=e.description,base_net=net("base"),
                dd_pct=base["equity_drawdown_pct"],trades=base["closed"],per_day=round(int(base["closed"])/231,5),
                combined_pct=base["peak_budget"],**{k:base[k] for k in ("buys","sells","worst_day_pct",
                "positive_weeks","negative_weeks","flat_weeks","week_count","worst_week_usd","median_week_usd",
                "median_week_pct","trail_updates","trail_exits","buy_breakouts","breakout_buy_net")},
                stress_net=net("stress"),stress_dd=stress["equity_drawdown_pct"],wide_net=net("wide"),
                omit_net=net("omit"),early_net=net("early"),late_net=net("late"),
                older_net=net("older") if name=="L21" else None,jan_net=net("jan") if name=="L21" else None,
                tick_net=tick("instant"),wire_net=tick("wire250"),check_net=tick("check150"),
                preflight_net=tick("both"),preflight_trades=checked["closed"],refresh_fills=checked["refresh_fills"],
                prior_net=tick("both","prior"),recent_net=tick("both","recent"),second_net=tick("second"),
                selected_early=picks[name]==key,passed=not fail,failed=" ".join(fail)))
    save("summary",table)
    print("Historical screen",[(r["test"],r["code"]) for r in table if r["passed"]])
    build()


def windows(c):
    """Secondary horizon check. Rebuild positions independently at each start."""
    from m1_calendar import EPOCH, _advance
    from datetime import timedelta
    study = engine(risk.load_extension()[0],EXT_END)
    m = study.f.m
    data = variants(study,risk.signals(study)[0][c.name])
    days = np.unique(m["time"]//DAY).tolist()
    choice = next(r["selected"] for r in read("selection",DOC) if r["test"]==c.name)
    answer = []
    for e in EXPERIMENTS:
        if e.code not in (choice,"R08","R10"):
            continue
        for d in days:
            day = EPOCH+timedelta(days=d)
            for n in (1,2):
                until = _advance(day,n)
                end = (until-EPOCH).days*DAY
                if end>EXT_END:
                    break
                b = AdaptiveBook(c,e,data[2],data[1],data[3])
                r = replay(b,m,data[0][e.signal],d*DAY,end)
                answer.append(dict(test=c.name,code=e.code,months=n,start=str(day),end_exclusive=str(until),
                                   end_usd=r["balance"],dd_pct=r["equity_drawdown_pct"],
                                   high=round(b.closed_peak,6),trades=r["closed"]))
        print("Restarts",c.name,e.code,len(answer),flush=True)
    save("windows-"+c.name,answer)


def window_report():
    stats = []
    for c in CASES:
        trials = read("windows-"+c.name,DOC)
        for key in sorted(set(t["code"] for t in trials)):
            for n,count in ((1,210),(2,189)):
                group = [t for t in trials if int(t["months"])==n and t["code"]==key]
                require(len(group)==len({t["start"] for t in group})==count,"Window coverage")
                balances = [float(r["end_usd"]) for r in group]
                stats.append(dict(test=c.name,code=key,months=n,windows=count,
                                  worst=min(balances),median=round(median(balances),6),best=max(balances),
                                  lost=sum(x<1000 for x in balances),doubled=sum(x>=2000 for x in balances),
                                  peak=max(float(t["high"]) for t in group)))
    save("window-summary",stats)


def newly_selected(study,months):
    """Extend the existing 0.5% WF1 selector, using only dates before the chosen month."""
    from m1_entry_rules import FIXED,choose,daily
    m = study.f.m
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)>=60 and all(b-a<=4 for a,b in zip(days,days[1:])),"Missing broker session history")
    original,hot = inputs(study)
    series = {}
    for c in FIXED:
        for mode,cost in (("base",1),("stress",2)):
            b = risk.AddBook(c,cost,hot=hot)
            replay(b,m,original[c.name],EXT_START,(days[-1]+1)*DAY)
            series[c.name,mode] = daily(days,b.ledger)
    schedule = {}
    for month in months:
        key,ranks = choose(series,month)
        require(max(row["last"] for row in ranks)<month+"-01","Future session in selection")
        schedule[month] = key
    return schedule


def fresh(folder):
    """Offline only. Read checksum-verified broker demo captures into a separate report."""
    from tempfile import mkdtemp
    from m1_execution_data import demo
    from m1_demo_observe import verify_capture
    bars,tape,coverage,start,end = demo(folder)
    require(start>=FINAL,"Demo quotes overlap research dates")
    warmup,_ = verify_capture(folder)
    baseline = history()[0]
    # Supply the WF1 scoring account with the full broker history, including
    # any complete warmup sessions between the archive and the new demo run.
    merged = {}
    for frame,data in baseline.items():
        later = bars[frame]
        if frame=="M1":
            later = np.concatenate([warmup,later])
        extra = later[later["time"]>=FINAL]
        merged[frame] = np.concatenate([data,extra.astype(data.dtype,copy=False)])
        require(np.all(np.diff(merged[frame]["time"])>0),"Overlapping market history")
    months = sorted({r["date"][:7] for r in coverage})
    prior_end = label(months[-1]+"-01")
    selection = newly_selected(engine(merged,prior_end),months)
    study = engine(bars,end)
    available,_ = inputs(study)
    chosen = {i:p for i,p in available["L21"].items()
              if i in available[selection[stamp(study.f.m["time"][i])[:7]]]}
    out = Path(mkdtemp(prefix="adaptive-demo-",dir=ROOT/"storage/app/private/signal-research"))
    save("coverage",coverage,out)
    save("monthly",[dict(month=k,choice=v) for k,v in selection.items()],out)
    candidates = {r["test"]:{"Base","R08","R10",r["selected"]} for r in read("selection",DOC)}
    quote_runs(study,tape,{"L21":available["L21"],"WF1":chosen},[("fresh",start,end)],out,candidates)
    print("Separate demo-only replay",out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo",type=Path,help="Verified m1_demo_observe archive")
    group.add_argument("--part",choices=("candles","ticks","report","windows"))
    args = parser.parse_args()
    if args.demo:
        fresh(args.demo)
        return
    DOC.mkdir(parents=True,exist_ok=True)
    for job in (candles,ticks,report,windows):
        if args.part is None or args.part==job.__name__:
            if job==windows:
                for c in CASES:
                    windows(c)
                window_report()
            else:
                job()


if __name__=="__main__":
    main()
