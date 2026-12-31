"""Independent short-horizon offline MT5 gold experiments."""
import argparse
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_adaptive as old
from m1_short_rules import ShortBook, CASES, BY_CODE, CONTROLS
from m1_sizing import replay
from m1_lab import (ROOT,DAY,EXT_START,EXT_END,JULY,TICK_START,END,FINAL,engine,
                    label,stamp,read,require,write,history,QuoteClock,COSTS,assert_control,
                    ledger_entries)

DOC = ROOT/"docs/research/m1-short-mt5-2026-12-26"
HORIZONS = (5,10,20)


def save(stem,rows,folder=DOC):
    require(len(rows)>0,"Missing "+stem)
    write(stem+".csv",rows,folder)


def features(study,selected=None):
    if selected is None:
        selected,_ = old.risk.signals(study)
    out = {}
    for c in old.CASES:
        if c.name not in selected:
            continue
        plans,strong,hot,atr = old.variants(study,selected[c.name])
        out[c.name] = c,plans["retest"],hot,strong,atr
    return out


def origin(e):
    return "WF1" if e.code=="W10" else "L21"


def account(data,e,**opts):
    c,plan,hot,strong,atr = data[origin(e)]
    return ShortBook(c,e,hot,strong,atr,**opts),plan


def day_label(d):
    return stamp(int(d)*DAY)[:10]


def starts(m,data,e,days,cost=1):
    """Simulate up to 20 sessions from each start, reading the 5/10/20 endpoints.

    All holdings close in the same broker session. Earlier balances depend
    only on exits through that date. Independent reruns audit the prefixes.
    """
    output = []
    for i,d in enumerate(days):
        if i+5>len(days):
            break
        last = days[min(i+20,len(days))-1]
        b,plan = account(data,e,cost=cost)
        result = replay(b,m,plan,d*DAY,(last+1)*DAY)
        require(not b.active and all(t["opened"]//DAY==t["closed"]//DAY for t in b.ledger),
                "Unresolved end of session")
        for n in HORIZONS:
            if i+n>len(days):
                continue
            final_day = days[i+n-1]
            ledger = [t for t in b.ledger if t["closed"]//DAY<=final_day]
            balance = 1000.+sum(t["usd"] for t in ledger)
            if final_day==last:
                require(abs(balance-result["balance"])<1e-5,"Prefix reconciliation")
            period = "early" if final_day*DAY<JULY else "late" if d*DAY>=JULY else "cross"
            output.append(dict(code=e.code,sessions=n,first=day_label(d),last=day_label(final_day),
                               phase=period,ordinal=i,closed=len(ledger),end_usd=round(balance,6)))
    return output


def rolling(batch=0,total=1):
    require(0<=batch<total<=len(CASES),"Invalid batch")
    study = engine(old.risk.load_extension()[0],EXT_END)
    data,m = features(study),study.f.m
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==231,"Expected 231 sessions")
    for e in CASES[batch::total]:
        output = starts(m,data,e,days)
        checks = []
        for n in HORIZONS:
            group = sorted((r for r in output if r["sessions"]==n),key=lambda r:r["end_usd"])
            require(len(group)==232-n,"Coverage")
            for item in (group[0],group[len(group)//2],group[-1]):
                b,plan = account(data,e)
                ref = replay(b,m,plan,label(item["first"]),label(item["last"])+DAY)
                require(abs(ref["balance"]-item["end_usd"])<1e-5 and
                        ref["closed"]==item["closed"],"Independent endpoint replay")
                checks.append(dict(**item,full_end=ref["balance"],dd_pct=ref["equity_drawdown_pct"]))
        save("windows-"+e.code,output,DOC/"details")
        save("audit-"+e.code,checks,DOC/"details")
        print(e.code,len(output),"short restarts checked",flush=True)


def simulate(data,e,m,phase,start,end,*,spread=.22,tape=None,cost=1,**opts):
    b,plan = account(data,e,cost=cost,**opts)
    if phase=="omit":
        skip = {label(x)//DAY for x in ("2026-03-18","2026-03-19")}
        plan = {i:p for i,p in plan.items() if m["time"][i]//DAY not in skip}
    result = replay(b,m,plan,start,end,spread=spread,ticks=tape)
    tr = b.ledger
    require(not b.active and b.peak_open<=10 and result["max_stop_budget_pct"]<=2.0000001 and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            len({t["opened"] for t in tr})==len(tr),"Position limit")
    require(abs(sum(t["usd"] for t in tr)-result["net_usd"])<1e-5 and
            all(t["context"]!="opposite" and t["opened"]//DAY==t["closed"]//DAY and
                t["closed"]-t["opened"]<=3600 and (not t["added"] or t["min_prior_r"]>=.25-1e-8)
                and t["side"]*(t["sl"]-t["original_sl"])>=-1e-8 and
                0<t["planned"]<=t["tier"]*t["basis"]/100+1e-8 for t in tr),"Trade reconciliation")
    if e.limits:
        require(all(t["portfolio_pct"]<=3.0000001 and t["projected_day_pct"]>=-3.0000001
                    for t in tr),"Budget exceeded")
    row = old.risk.measure(data[origin(e)][0],2.,phase,result,b)
    del row["risk_pct"]
    lo,hi = m["time"].searchsorted([start,end])
    weeks = old.weekly(tr,np.unique(m["time"][lo:hi]//DAY))
    vals = [r["net"] for r in weeks]
    row.update(code=e.code,description=e.description,
               over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in tr),
               peak_budget=round(max((t["portfolio_pct"] for t in tr),default=0.),6),
               positive_weeks=sum(v>0 for v in vals),negative_weeks=sum(v<0 for v in vals),
               flat_weeks=vals.count(0),week_count=len(vals),median_week_usd=round(median(vals),6),
               worst_week_usd=min(vals),trail_updates=b.trail_updates)
    return row,b,weeks


def reference(name):
    return {(r["test"],r["code"],r["phase"],r.get("timing","")):r for r in read(name,old.DOC)}


def check(e,r,refs,timing=""):
    if e.code in CONTROLS and r["phase"]!="early_stress":
        assert_control(r,refs[CONTROLS[e.code]+(r["phase"],timing)])


def choose(early,windows):
    ranks = []
    for e in CASES:
        if e.code in CONTROLS:
            continue
        r,q = [early[e.code,k] for k in ("early","early_stress")]
        values = [float(t["end_usd"]) for t in windows if t["code"]==e.code and
                  int(t["sessions"])==5 and t["phase"]=="early"]
        require(values and all(label(t["last"])<JULY for t in windows if t["phase"]=="early"),
                "Invalid early period")
        ok = (float(r["net_usd"])>0 and float(q["net_usd"])>0 and int(r["closed"])>=60
              and float(r["equity_drawdown_pct"])<20)
        ranks.append(dict(code=e.code,eligible=ok,profitable=sum(v>1000 for v in values),
                          windows=len(values),median_end=median(values),net=float(r["net_usd"]),
                          trades=r["closed"],dd=r["equity_drawdown_pct"],stress_net=q["net_usd"]))
    pick = max((r for r in ranks if r["eligible"]),
               key=lambda r:(r["profitable"],r["median_end"],r["net"]),default=None)
    for r in ranks:
        r["selected"] = r is pick
    return ranks


def windows_for(name):
    return [r for e in CASES for r in read(name+"-"+e.code,DOC/"details")]


def select():
    refs = reference("candles")
    dev = engine(old.risk.load_extension()[0],JULY)
    develop = features(dev)
    results = {}
    for e in CASES:
        for phase,cost in (("early",1),("early_stress",2)):
            r,_,_ = simulate(develop,e,dev.f.m,phase,EXT_START,JULY,cost=cost)
            check(e,r,refs)
            results[e.code,phase] = r
    save("early",list(results.values()))
    ranks = choose(results,windows_for("windows"))
    save("selection",ranks)
    print("February-June choice",[r for r in ranks if r["selected"]],flush=True)


def candles():
    from m1_quality import january,JAN
    import m1_execution_2025 as earlier
    read("selection",DOC)
    refs = reference("candles")
    bars = old.risk.load_extension()[0]
    study = engine(bars,EXT_END)
    data,m = features(study),study.f.m
    develop = features(engine(bars,JULY))
    for name,(_,plan,hot,strong,_) in data.items():
        require({i:p for i,p in plan.items() if m["time"][i]<JULY}==develop[name][1] and
                {t for t in hot if t<JULY}==develop[name][2] and
                {t for t in strong if t<JULY}==develop[name][3],"Future data changed early signals")
    rows,trades,weeks = [],[],[]
    for e in CASES:
        for phase,opts in (*COSTS,("omit",{}),("late",{})):
            r,b,w = simulate(data,e,m,phase,JULY if phase=="late" else EXT_START,EXT_END,**opts)
            check(e,r,refs)
            rows.append(r)
            if phase=="base":
                require(r["days"]==231,"Coverage")
                trades.extend(ledger_entries(data[origin(e)][0],b,code=e.code))
                weeks.extend(dict(code=e.code,**x) for x in w)
                print(e.code,r["net_usd"],r["equity_drawdown_pct"],r["positive_weeks"],flush=True)
    past,_,_,_ = earlier.history(np.load(earlier.CACHE,allow_pickle=False))
    for phase,st,a,z in (("older",past,earlier.START,earlier.END),("jan",january(bars),JAN,EXT_START)):
        previous = features(st,{"L21":old.inputs(st)[0]["L21"]})
        for e in CASES:
            if origin(e)=="L21":
                r,_,_ = simulate(previous,e,st.f.m,phase,a,z)
                check(e,r,refs)
                rows.append(r)
    save("candles",rows)
    save("trades",trades)
    save("weekly",weeks)


def ticks():
    read("selection",DOC)
    bars,tape,coverage,_ = history()
    require(len(coverage)==15 and len(tape)==6416280,"Unexpected quote archive")
    refs = reference("ticks")
    study,clock = engine(bars,FINAL),QuoteClock(tape)
    data,m = features(study),study.f.m
    rows,trades,requests,short = [],[],[],[]
    for e in CASES:
        for timing,pre,wire,extra in old.TIMES:
            opts = dict(tape=tape,clock=clock,pre=pre,wire=wire,extra=extra)
            for phase,a,z in (("prior",TICK_START,END),("recent",END,FINAL),("all",TICK_START,FINAL)):
                row,b,_ = simulate(data,e,m,phase,a,z,**opts)
                check(e,row,refs,timing)
                require(sum(q["status"]=="filled" for q in b.requests)==row["closed"]
                        and all(q["status"]!="submitted" for q in b.requests),"Unresolved order")
                row.update(timing=timing,check_ms=pre,transit_ms=wire,recheck_ms=extra,
                           prepared=len(b.requests),requoted=sum(q["refresh"] for q in b.requests),
                           refresh_fills=sum(t["refreshed"] for t in b.ledger))
                rows.append(row)
                if phase=="all":
                    c = data[origin(e)][0]
                    trades.extend(ledger_entries(c,b,code=e.code,timing=timing))
                    requests.extend(dict(test=c.name,code=e.code,timing=timing,**x) for x in b.requests)
            if timing=="both":
                for n in (5,10):
                    for i in range(16-n):
                        first,last = coverage[i]["date"],coverage[i+n-1]["date"]
                        row,b,_ = simulate(data,e,m,"restart",label(first),label(last)+DAY,**opts)
                        require(row["days"]==n,"Incomplete quote restart")
                        short.append(dict(code=e.code,sessions=n,first=first,last=last,
                                          closed=row["closed"],end_usd=row["balance"],
                                          dd_pct=row["equity_drawdown_pct"]))
        print(e.code,"quote tests complete",flush=True)
    save("ticks",rows)
    save("tick-trades",trades)
    save("requests",requests)
    save("tick-windows",short)
    save("coverage",coverage)


def sensitivity():
    """After selection, separate December market conditions from execution effects."""
    bars,tape,coverage,_ = history()
    quote_study = engine(bars,FINAL)
    quotes = features(quote_study)
    study = engine(old.risk.load_extension()[0],EXT_END)
    data,m = features(study),study.f.m
    paired,stress = [],[]
    dates = [label(r["date"])//DAY for r in coverage]
    days = np.unique(m["time"]//DAY).tolist()
    for e in CASES:
        r,_,_ = simulate(quotes,e,quote_study.f.m,"matched",TICK_START,FINAL)
        require(r["days"]==len(dates),"Quote pairing")
        paired.append(r)
        if e.code in ("R02","S06","S07","W10"):
            stress.extend(starts(m,data,e,days,cost=2))
    save("matched-december",paired)
    save("stress-windows",stress)


def horizons(windows,phase,ns=HORIZONS):
    output = {}
    for n in ns:
        returns = {}
        for t in windows:
            if int(t["sessions"])!=n:
                continue
            if phase in ("early","late") and t["phase"]!=phase:
                continue
            if phase=="disjoint" and int(t["ordinal"])%n:
                continue
            obs = returns.setdefault(t["code"],{})
            k = (t["first"],t["last"])
            require(k not in obs,"Duplicate window")
            obs[k] = float(t["end_usd"])
        ref = returns["R02"]
        for code,obs in returns.items():
            require(obs.keys()==ref.keys(),"Unmatched dates")
            delta = [obs[k]-ref[k] for k in obs]
            x = list(obs.values())
            gain = sum(v>1000 for v in x)
            output[code,n] = dict(code=code,sessions=n,phase=phase,windows=len(x),profitable=gain,
                losing=sum(v<1000 for v in x),flat=x.count(1000),positive_pct=round(gain*100/len(x),6),
                worst_end=min(x),median_end=round(median(x),6),best_end=max(x),
                loss10=sum(v<=900 for v in x),median_delta=round(median(delta),6),
                ahead=sum(v>0 for v in delta),worst_start=min(obs,key=obs.get)[0])
    return output


def report():
    from m1_short_dashboard import build
    windows,audit = windows_for("windows"),windows_for("audit")
    require((len(windows),len(audit))==(8593,117),"Incomplete restarts")
    save("windows",windows)
    save("window-audit",audit)
    allh = horizons(windows,"all")
    early,late,disjoint = (horizons(windows,k) for k in ("early","late","disjoint"))
    save("horizons",list(allh.values()))
    save("split-summary",[*early.values(),*late.values(),*disjoint.values()])
    save("stress-summary",list(horizons(read("stress-windows",DOC),"stress").values()))
    save("quote-summary",list(horizons(read("tick-windows",DOC),"quotes",(5,10)).values()))
    initial = {(t["code"],t["phase"]):t for t in read("early",DOC)}
    selection = read("selection",DOC)
    require(all({k:str(v) for k,v in item.items()}==record
                for item,record in zip(choose(initial,windows),selection)) and len(selection)==10,
            "Selection changed")
    selected = {t["code"] for t in selection if t["selected"]=="True"}
    results = {(t["code"],t["phase"]):t for t in read("candles",DOC)}
    ticks = {(t["code"],t["phase"],t["timing"]):t for t in read("ticks",DOC)}
    dec = {t["code"]:t for t in read("matched-december",DOC)}
    require(len(results)==89 and len(ticks)==195 and len(initial)==26,"Missing results")
    rows = []
    for e in CASES:
        code = e.code
        base,wide,stress,omit,july = [results[code,p] for p in ("base","wide","stress","omit","late")]
        instant,both,second = [ticks[code,"all",k] for k in ("instant","both","second")]
        one,two = [ticks[code,k,"both"] for k in ("prior","recent")]
        checks = {"positive_"+str(n):late[code,n]["profitable"]*2>late[code,n]["windows"] for n in HORIZONS}
        checks.update(beat_reference=late[code,5]["profitable"]>late["R02",5]["profitable"],
                      weeks=int(base["positive_weeks"])>int(base["negative_weeks"]),
                      base_dd=float(base["equity_drawdown_pct"])<20,
                      stress_dd=float(stress["equity_drawdown_pct"])<20,
                      enough_fills=int(both["closed"])>=20)
        for k,row in zip(("july","wide","stress","omit","instant","combined","second","prior","recent"),
                         (july,wide,stress,omit,instant,both,second,one,two)):
            checks[k] = float(row["net_usd"])>0
        failures = [k for k,ok in checks.items() if not ok]
        rows.append(dict(code=code,description=e.description,selected=code in selected,passed=not failures,
                         failed_checks=" ".join(failures),base_net=base["net_usd"],
                         dd_pct=base["equity_drawdown_pct"],trades=base["closed"],
                         positive_weeks=base["positive_weeks"],negative_weeks=base["negative_weeks"],
                         week_count=base["week_count"],stress_net=stress["net_usd"],
                         stress_dd=stress["equity_drawdown_pct"],wide_net=wide["net_usd"],
                         late_net=july["net_usd"],omit_net=omit["net_usd"],
                         matched_net=dec[code]["net_usd"],tick_net=instant["net_usd"],
                         preflight_net=both["net_usd"],fills=both["closed"],second_net=second["net_usd"],
                         prior_net=one["net_usd"],recent_net=two["net_usd"],
                         retained_pct=round(100*float(base["net_usd"])/float(results["R02","base"]["net_usd"]),4)))
    save("summary",rows)
    build()
    print(len(windows),"periods;",len(audit),"prefix checks;",sum(t["passed"] for t in rows),"passed")


def demo_comparison(bars,tape,coverage,start,end):
    """Return only simulated fills, including zero-trade results on quiet sessions."""
    study = engine(bars,end)
    data = features(study,{"L21":old.inputs(study)[0]["L21"]})
    rows,trades,requests = [],[],[]
    clock = QuoteClock(tape)
    for code in ("R02","S06","S07"):
        for timing,pre,wire,extra in old.TIMES:
            row,b,_ = simulate(data,BY_CODE[code],study.f.m,"demo",start,end,tape=tape,
                               clock=clock,pre=pre,wire=wire,extra=extra)
            require(row["days"]==len(coverage) and
                    sum(q["status"]=="filled" for q in b.requests)==row["closed"] and
                    all(q["status"]!="submitted" for q in b.requests),"Incomplete demo replay")
            row.update(timing=timing,check_ms=pre,transit_ms=wire,recheck_ms=extra)
            rows.append(row)
            trades.extend(ledger_entries(data["L21"][0],b,code=code,timing=timing))
            requests.extend(dict(code=code,timing=timing,**x) for x in b.requests)
    return rows,trades,requests


def fresh(folder):
    """Accept a verified offline demo archive only. Keep its results separate."""
    from tempfile import mkdtemp
    from m1_execution_data import demo
    bars,tape,coverage,start,end = demo(folder)
    require(start>=FINAL,"Demo capture overlaps tuning dates")
    rows,trades,requests = demo_comparison(bars,tape,coverage,start,end)
    out = Path(mkdtemp(prefix="short-demo-",dir=ROOT/"storage/app/private/signal-research"))
    for name,records in (("coverage",coverage),("ticks",rows),("tick-trades",trades),("requests",requests)):
        if records:
            save(name,records,out)
    print("Offline demo comparison",out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parts = ("rolling","select","candles","ticks","sensitivity","report")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo",type=Path,help="Offline demo capture folder from m1_demo_observe")
    group.add_argument("--part",choices=("all",*parts),default="all")
    parser.add_argument("--batch",nargs=2,type=int,default=(0,1),metavar=("NUMBER","TOTAL"))
    args = parser.parse_args()
    if args.part!="rolling" and args.batch!= (0,1):
        parser.error("--batch only applies to --part rolling")
    if args.demo:
        fresh(args.demo)
        return
    (DOC/"details").mkdir(parents=True,exist_ok=True)
    for part in parts:
        if args.part in ("all",part):
            if part=="rolling":
                rolling(*args.batch)
            else:
                globals()[part]()


if __name__=="__main__":
    main()
