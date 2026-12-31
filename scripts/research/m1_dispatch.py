"""Offline MT5 market and request-timing experiments for the frozen S06 strategy."""
import argparse
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_short as s
from m1_dispatch_rules import FILTERS,POLICIES,DispatchBook,gates
from m1_lab import (ROOT,DAY,EXT_START,EXT_END,JULY,TICK_START,END,FINAL,engine,
                    label,stamp,read,require,history,QuoteClock,COSTS,assert_control,ledger_entries)

DOC = ROOT/"docs/research/m1-dispatch-mt5-2026-12-26"
DETAILS = DOC/"details"
S06 = s.BY_CODE["S06"]
GRID = [(a,b) for a in (0,50,150,300) for b in (0,100,250,500)]
MAIN = (150,250)


def save(stem,rows,folder=DOC):
    folder.mkdir(parents=True,exist_ok=True)
    s.save(stem,rows,folder)


def markets(study):
    c,signals,hot,strong,atr = s.features(study,{"L21":s.old.inputs(study)[0]["L21"]})["L21"]
    groups = {code:{} for code in FILTERS}
    for i,p in signals.items():
        for code in gates(study.f.m,i,p,study.model.body[30][study.idx[i]]):
            groups[code][i] = p
    require(groups["S06"]==signals,"Baseline changed")
    return {code:{"L21":(c,plan,hot,strong,atr)} for code,plan in groups.items()}


def candle_record(data,code,m,phase,start,end,**opts):
    r,b,weeks = s.simulate(data,S06,m,phase,start,end,**opts)
    r.update(code=code,description=FILTERS[code])
    if code=="S06":
        file = "early" if phase.startswith("early") else "candles"
        prior = next(t for t in read(file,s.DOC) if t["code"]==code and t["phase"]==phase)
        assert_control(r,prior)
    return r,b,weeks


def rolling(batch=0,total=1):
    require(0<=batch<total<=len(FILTERS),"Invalid batch")
    study = engine(s.old.risk.load_extension()[0],EXT_END)
    m,data = study.f.m,markets(study)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==231,"Unexpected duration")
    for code in list(FILTERS)[batch::total]:
        records = s.starts(m,data[code],S06,days)
        require(len(records)==661,"Missing restarts")
        for r in records:
            r["code"] = code
        if code=="S06":
            ref = [r for r in read("windows",s.DOC) if r["code"]==code]
            require([{k:str(v) for k,v in r.items()} for r in records]==ref,"Baseline windows")
        save("windows-"+code,records,DETAILS)
        print(code,"restarts complete",flush=True)


def select():
    study = engine(s.old.risk.load_extension()[0],JULY)
    m,data = study.f.m,markets(study)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==106 and (days[-1]+1)*DAY<=JULY,"Selection dates")
    ranks,results,windows = [],[],[]
    for code,d in data.items():
        base,stress = [candle_record(d,code,m,name,EXT_START,JULY,cost=cost)[0]
                       for name,cost in (("early",1),("early_stress",2))]
        results.extend((base,stress))
        # A separate replay with all post-June candles removed.
        five = [dict(t,code=code) for t in s.starts(m,d,S06,days) if t["sessions"]==5]
        windows.extend(five)
        require(len(five)==102,"Initial windows")
        gains = sum(t["end_usd"]>1000 for t in five)
        if code=="S06":
            minimum = base["closed"]*.70
        eligible = (code!="S06" and base["closed"]>=minimum and gains*2>=len(five) and
                    all(t["net_usd"]>0 and t["equity_drawdown_pct"]<20 for t in (base,stress)))
        ranks.append(dict(code=code,eligible=eligible,profitable=gains,total=len(five),trades=base["closed"],
                          net=base["net_usd"],stress_net=stress["net_usd"],
                          dd=base["equity_drawdown_pct"],stress_dd=stress["equity_drawdown_pct"]))
    pick = max((t for t in ranks if t["eligible"]),
               key=lambda t:(t["profitable"],t["stress_net"],t["net"]),default=ranks[0])
    for t in ranks:
        t["selected"] = t is pick
    save("early",results)
    save("early-windows",windows)
    save("selection",ranks)
    print("Early selection",pick,flush=True)


def chosen():
    winners = [r["code"] for r in read("selection",DOC) if r["selected"]=="True"]
    require(len(winners)==1,"Missing selection")
    return winners[0]


def candles():
    chosen()
    bars = s.old.risk.load_extension()[0]
    st = engine(bars,EXT_END)
    data,m = markets(st),st.f.m
    early = markets(engine(bars,JULY))
    rows,trades,weeks = [],[],[]
    for code,d in data.items():
        _,plans,hot,strong,_ = d["L21"]
        ref = early[code]["L21"]
        require({i:p for i,p in plans.items() if m["time"][i]<JULY}==ref[1] and
                {t for t in hot if t<JULY}==ref[2] and {t for t in strong if t<JULY}==ref[3],
                "Market rule uses future information")
        for phase,opts in (*COSTS,("omit",{}),("late",{})):
            r,b,w = candle_record(d,code,m,phase,JULY if phase=="late" else EXT_START,EXT_END,**opts)
            rows.append(r)
            if phase=="base":
                trades.extend(ledger_entries(d["L21"][0],b,code=code))
                weeks.extend(dict(code=code,**t) for t in w)
                print(code,r["closed"],r["net_usd"],r["equity_drawdown_pct"],flush=True)
    # Additional historical context. Both periods appeared in older studies.
    import m1_execution_2025 as past
    from m1_quality import january,JAN
    older = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    for phase,study,a,z in (("older",older,past.START,past.END),("jan",january(bars),JAN,EXT_START)):
        for code,d in markets(study).items():
            rows.append(candle_record(d,code,study.f.m,phase,a,z)[0])
    save("candles",rows)
    save("trades",trades)
    save("weekly",weeks)


def quote_trial(data,m,clock,code,policy,phase,a,z,pre,wire,extra=0,cost=1):
    c,plan,hot,strong,atr = data["L21"]
    b = DispatchBook(c,S06,hot,strong,atr,clock=clock,policy=policy,pre=pre,
                     wire=wire,extra=extra,cost=cost)
    r = s.replay(b,m,plan,a,z,ticks=clock.tape)
    tr,requests = b.ledger,b.requests
    require(sum(t["status"]=="filled" for t in requests)==r["closed"] and
            not any(t["status"]=="submitted" for t in requests),"Unresolved request")
    require(all(t["book_pct"]<=3.0000001 and t["projected"]>=-3.0000001 and
                t["planned_pct"]<=t["tier"]+1e-7 and not (t["refresh"] and t["added"])
                for t in requests),"Quote budget or refresh policy")
    require(abs(sum(t["usd"] for t in tr)-r["net_usd"])<1e-5 and
            len({t["opened"] for t in tr})==len(tr) and b.peak_open<=10 and
            all(t["opened"]//DAY==t["closed"]//DAY for t in tr),"Settlement discrepancy")
    row = s.old.risk.measure(c,2.,phase,r,b)
    row.pop("risk_pct")
    counts = Counter(t["gate"] for t in b.trace)
    row.update(code=code,policy=policy,check_ms=pre,wire_ms=wire,recheck_ms=extra,
               changed=sum(t["status"]=="quote_changed" for t in requests),
               refreshed=sum(t["refresh"] for t in requests),
               refresh_fills=sum(t["refreshed"] for t in tr),
               outside=counts["outside_tolerance"],worse=counts["worse_quote"],
               over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in tr))
    return row,b


def ticks(batch=0,total=1):
    require(0<=batch<total<=len(FILTERS),"Bad quote split")
    chosen()
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Changed feed")
    study,clock = engine(bars,FINAL),QuoteClock(tape)
    data,m = markets(study),study.f.m
    refs = {(t["phase"],t["timing"]):t for t in read("ticks",s.DOC) if t["code"]=="S06"}
    modes = {(0,0):"instant",(0,250):"wire250",(150,0):"check150",MAIN:"both"}
    runs = [("all",TICK_START,FINAL,pre,wire,0,1) for pre,wire in GRID]
    runs.extend([("second",TICK_START,FINAL,*MAIN,150,1),("stress",TICK_START,FINAL,*MAIN,0,2),
                 ("prior",TICK_START,END,*MAIN,0,1),("recent",END,FINAL,*MAIN,0,1)])
    for code in list(FILTERS)[batch::total]:
        rows,trades,orders,events = [],[],[],[]
        for policy in POLICIES:
            for phase,a,z,pre,wire,extra,cost in runs:
                r,b = quote_trial(data[code],m,clock,code,policy,phase,a,z,pre,wire,extra,cost)
                name = modes.get((pre,wire)) if phase=="all" else phase
                if code=="S06" and policy=="E0" and name and phase!="stress":
                    src = phase if phase in ("prior","recent") else "all"
                    assert_control(r,refs[src,"both" if src!="all" else name])
                rows.append(r)
                if name:
                    key = dict(code=code,policy=policy,scenario=name)
                    trades.extend(ledger_entries(data[code]["L21"][0],b,**key))
                    orders.extend(dict(**key,**t) for t in b.requests)
                    events.extend(dict(**key,**t) for t in b.trace)
        require(len(rows)==100,"Incomplete timings")
        for stem,group in (("ticks",rows),("tick-trades",trades),("requests",orders),("signals",events)):
            if group:
                save(stem+"-"+code,group,DETAILS)
        print(code,"quote runs",len(rows),flush=True)


def merge(stem):
    result = [t for code in FILTERS for t in read(stem+"-"+code,DETAILS)]
    save(stem,result)
    return result


def window_stats(rows):
    output = {}
    for phase in ("early","late","all","nonoverlapping"):
        for n in s.HORIZONS:
            dates = {}
            for code in FILTERS:
                group = [t for t in rows if int(t["sessions"])==n and t["code"]==code
                         and (phase=="all" or phase==t["phase"] or
                              (phase=="nonoverlapping" and int(t["ordinal"])%n==0))]
                matched = {(t["first"],t["last"]):float(t["end_usd"]) for t in group}
                if code=="S06":
                    dates = matched
                require(matched.keys()==dates.keys() and len(matched)==len(group)>0,"Unmatched periods")
                values = list(matched.values())
                output[code,phase,n] = dict(code=code,phase=phase,sessions=n,total=len(values),
                    profitable=sum(x>1000 for x in values),losing=sum(x<1000 for x in values),
                    flat=values.count(1000.),median=round(median(values),6),worst=min(values),
                    best=max(values),ahead_s06=sum(matched[k]>dates[k] for k in matched))
    save("horizons",list(output.values()))
    return output


def summarize_candles():
    windows = merge("windows")
    require(len(windows)==7271 and
            read("early-windows",DOC)==[t for t in windows if t["phase"]=="early" and t["sessions"]=="5"],
            "Early windows changed")
    h = window_stats(windows)
    results = {(t["code"],t["phase"]):t for t in read("candles",DOC)}
    require(len(results)==77,"Missing candle scenario")
    rows=[]
    for code,name in FILTERS.items():
        base,stress,late,wide,omit = [results[code,p] for p in ("base","stress","late","wide","omit")]
        w,v = h[code,"all",5],h[code,"late",5]
        checks = {"net_"+p:float(results[code,p]["net_usd"])>0 for p in ("base","stress","late","wide","omit")}
        checks.update(drawdown=float(base["equity_drawdown_pct"])<20,
                      stress_drawdown=float(stress["equity_drawdown_pct"])<20,
                      weeks=int(base["positive_weeks"])>int(base["negative_weeks"]),
                      improve_5=code=="S06" or v["profitable"]>h["S06","late",5]["profitable"])
        for n in s.HORIZONS:
            a = h[code,"late",n]
            checks["later_"+str(n)] = a["profitable"]*2>a["total"]
        rows.append(dict(code=code,description=name,selected=code==chosen(),
            base_net=base["net_usd"],dd_pct=base["equity_drawdown_pct"],trades=base["closed"],
            positive_weeks=base["positive_weeks"],week_count=base["week_count"],
            stress_net=stress["net_usd"],stress_dd=stress["equity_drawdown_pct"],
            wide_net=wide["net_usd"],omit_net=omit["net_usd"],late_net=late["net_usd"],
            late_wins=v["profitable"],late_total=v["total"],median5=w["median"],
            profitable5=w["profitable"],total5=w["total"],
            candle_pass=all(checks.values()),failed=" ".join(k for k,p in checks.items() if not p)))
    save("summary",rows)
    return {r["code"]:r for r in rows}


def summarize_execution(candle):
    ticks = merge("ticks")
    require(len(ticks)==1100,"Missing timing tests")
    rows=[]
    for code in FILTERS:
        for policy,name in POLICIES.items():
            trials = [r for r in ticks if (r["code"],r["policy"])==(code,policy)]
            timings = {(int(r["check_ms"]),int(r["wire_ms"])):r for r in trials if r["phase"]=="all"}
            others = {r["phase"]:r for r in trials if r["phase"]!="all"}
            require(set(timings)==set(GRID) and len(others)==4 and len(trials)==20,"Timing coverage")
            main = timings[MAIN]
            grid_net = [float(t["net_usd"]) for t in timings.values()]
            profits = sum(n>0 for n in grid_net)
            figures = {k+"_net":float(r["net_usd"]) for k,r in
                       dict(others,instant=timings[0,0],combined=main).items()}
            checks = {k:x>0 for k,x in figures.items()}
            checks.update(fills=int(main["closed"])>=20,timings=profits>=12)
            passed = candle[code]["candle_pass"] and all(checks.values())
            failure = " ".join([*candle[code]["failed"].split(),*[k for k,p in checks.items() if not p]])
            rows.append(dict(code=code,policy=policy,policy_name=name,**figures,
                fills=main["closed"],dd_pct=main["equity_drawdown_pct"],passed=passed,
                timings_positive=profits,timings_total=len(timings),timings_min=min(grid_net),
                timings_median=round(median(grid_net),6),timings_max=max(grid_net),
                positive_both_halves=figures["prior_net"]>0 and figures["recent_net"]>0,
                failed=failure))
    save("execution",rows)
    print("Main profits",sum(r["combined_net"]>0 for r in rows),"of",len(rows),
          "passes",sum(r["passed"] for r in rows))


def attribution(ledger):
    """Split P&L difference into common entries, excluded entries and new entries."""
    def subset(scenario):
        return {(x["opened"],x["side"]):x for x in ledger if x["code"]=="S06" and
                x["policy"]=="E0" and x["scenario"]==scenario}
    ref = subset("instant")
    totals,entries = [],[]
    for name in ("wire250","check150","both","second"):
        obs = subset(name)
        parts = Counter()
        for key in sorted(ref.keys()|obs.keys()):
            a,b = ref.get(key),obs.get(key)
            first,last = (float(t["usd"]) if t else 0. for t in (a,b))
            kind = "matched" if a and b else "excluded" if a else "new"
            # Value the matched lot change at the original per-lot profit.
            size = (float(b["lots"])/float(a["lots"])-1)*first if a and b else 0.
            parts[kind] += last-first
            parts["size"] += size
            entries.append(dict(scenario=name,opened=key[0],side=key[1],kind=kind,
                instant_pnl=round(first,6),new_pnl=round(last,6),difference=round(last-first,6),
                instant_lots=a["lots"] if a else "",new_lots=b["lots"] if b else "",
                size_effect=round(size,6)))
        net = sum(float(t["usd"]) for t in obs.values())
        delta = net-sum(float(t["usd"]) for t in ref.values())
        require(abs(delta-sum(parts[k] for k in ("excluded","new","matched")))<1e-6,
                "Attribution failed")
        totals.append(dict(scenario=name,fills=len(obs),net=round(net,6),difference=round(delta,6),
            matched=len(obs.keys()&ref.keys()),excluded=len(ref.keys()-obs.keys()),
            added=len(obs.keys()-ref.keys()),matched_net_change=round(parts["matched"],6),
            size_effect=round(parts["size"],6),excluded_effect=round(parts["excluded"],6),
            new_effect=round(parts["new"],6)))
    save("attribution",totals)
    save("matched-entries",entries)


def report():
    from m1_dispatch_dashboard import build
    candle = summarize_candles()
    summarize_execution(candle)
    attribution(merge("tick-trades"))
    merge("requests")
    merge("signals")
    build()


def compare_demo(bars,tape,coverage,start,end):
    """Replay the frozen research cases on an offline archive without updating the selection."""
    study,clock = engine(bars,end),QuoteClock(tape)
    data = markets(study)
    rows,trades,requests = [],[],[]
    for code,policy in (("S06","E0"),("F04","E2"),("S06","E3"),("F02","E3")):
        for name,pre,wire,extra,cost in (("instant",0,0,0,1),("both",*MAIN,0,1),
                                         ("second",*MAIN,150,1),("stress",*MAIN,0,2)):
            r,b = quote_trial(data[code],study.f.m,clock,code,policy,name,start,end,pre,wire,extra,cost)
            require(r["days"]==len(coverage),"Incomplete demo replay")
            rows.append(r)
            key = dict(code=code,policy=policy,scenario=name)
            trades.extend(ledger_entries(data[code]["L21"][0],b,**key))
            requests.extend(dict(**key,**t) for t in b.requests)
    return rows,trades,requests


def fresh(folder):
    from tempfile import mkdtemp
    from m1_execution_data import demo
    bars,tape,coverage,start,end = demo(folder)
    require(start>=FINAL,"Archive overlaps research data")
    rows,trades,requests = compare_demo(bars,tape,coverage,start,end)
    out = Path(mkdtemp(prefix="dispatch-demo-",dir=ROOT/"storage/app/private/signal-research"))
    for stem,records in (("coverage",coverage),("ticks",rows),("tick-trades",trades),("requests",requests)):
        if records:
            save(stem,records,out)
    print("Offline demo replay",out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    parts = ("select","rolling","candles","ticks","report","sensitivity")
    group.add_argument("--part",choices=(*parts,"all"),default="all")
    group.add_argument("--demo",type=Path,help="Verified offline capture from m1_demo_observe")
    parser.add_argument("--batch",nargs=2,type=int,metavar=("NUMBER","TOTAL"),default=(0,1))
    args = parser.parse_args()
    if args.part not in ("rolling","ticks") and args.batch!=(0,1):
        parser.error("--batch only applies to rolling and ticks")
    if args.demo:
        fresh(args.demo)
        return
    for task in parts:
        if args.part not in ("all",task):
            continue
        if task=="sensitivity":
            from m1_dispatch_sensitivity import run
            run()
        elif task in ("rolling","ticks"):
            globals()[task](*args.batch)
        else:
            globals()[task]()


if __name__=="__main__":
    main()
