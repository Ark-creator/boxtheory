"""New M1 entry and management experiments on archived MT5 data only."""
import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path
from statistics import median
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_dispatch as prev
from m1_pace_entries import entries
from m1_short_rules import ShortBook
from m1_lab import (ROOT,DAY,EXT_START,EXT_END,JULY,TICK_START,END,FINAL,engine,label,stamp,
                    read,require,history,QuoteClock,assert_control,ledger_entries,COSTS)

DOC = ROOT/"docs/research/m1-pace-mt5-2026-12-27"
PARTS = DOC/"details"
NAMES = {"S06":"Original daily pause", "P01":"Volume-weighted reclaim",
         "P02":"Bollinger band reentry", "P03":"Inside bar breakout",
         "P04":"Compression retest", "P05":"Prior hour sweep",
         "P06":"EMA20 reclaim", "P07":"30-minute expiry",
         "P08":"3R target cap", "P09":"ATR trailing exit",
         "P10":"Pause after one loss","P11":"Reset loss count daily",
         "P12":"Carry at most one loss"}
S06 = prev.S06
s = prev.s


def save(name,rows,folder=DOC):
    prev.save(name,rows,folder)


class PaceBook(ShortBook):
    def __init__(self,code,*args,**opts):
        self.strategy = code
        super().__init__(*args,**opts)

    def step(self,minute,*args,**opts):
        if minute//DAY!=self.day:
            if self.strategy=="P11":
                self.streak = 0
            if self.strategy=="P12":
                self.streak = min(self.streak,1)
        return super().step(minute,*args,**opts)

    def finish(self,minute,event):
        super().finish(minute,event)
        if self.strategy=="P10" and self.ledger[-1]["usd"]<0:
            self.day_pause = True


def prepare(study):
    c,base,hot,strong,atr = s.features(study,{"L21":s.old.inputs(study)[0]["L21"]})["L21"]
    extra = entries(study)
    require(set(extra)==set(list(NAMES)[1:7]),"Unexpected entry family")
    out = {}
    for code in NAMES:
        case = replace(c,minutes=30) if code=="P07" else replace(c,cap=3) if code=="P08" else c
        exp = replace(S06,trail=True) if code=="P09" else S06
        stream,flags = base,strong
        if code in extra:
            stream = extra[code]
            # All alternatives use unique period numbers above 10, so the original
            # special-case BUY breakout replacement cannot affect them.
            plans,flags,_,_ = s.old.variants(study,stream)
            require(plans["retest"]==stream,"Extra transformation")
        out[code] = (case,exp,hot,flags,atr),stream
    return out


def replay(m,data,code,start,end,*,spread=.22,clock=None,omit=(),**opts):
    args,plan = data[code]
    if omit:
        plan = {i:p for i,p in plan.items() if m["time"][i]//DAY not in omit}
    b = PaceBook(code,*args,clock=clock,**opts)
    result = s.replay(b,m,plan,start,end,spread=spread,ticks=clock.tape if clock else None)
    tr = b.ledger
    require(not b.active and result["max_stop_budget_pct"]<=2.0000001 and b.peak_open<=10 and
            abs(sum(t["usd"] for t in tr)-result["net_usd"])<1e-5,"Account mismatch")
    require(all(t["portfolio_pct"]<=3.0000001 and t["projected_day_pct"]>=-3.0000001 and
                t["context"]!="opposite" and t["closed"]//DAY==t["opened"]//DAY and
                t["closed"]-t["opened"]<=args[0].minutes*60 and
                0<t["planned"]<=t["tier"]*t["basis"]/100+1e-7 and
                t["side"]*(t["sl"]-t["original_sl"])>=-1e-8 for t in tr),"Trade or budget mismatch")
    return result,b


def measure(m,data,code,phase,start,end,**opts):
    result,b = replay(m,data,code,start,end,**opts)
    tr = b.ledger
    require(len(set(t["opened"] for t in tr))==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10,"Daily count")
    r = s.old.risk.measure(b.case,2.,phase,result,b)
    del r["risk_pct"]
    days = np.unique(m["time"][m["time"].searchsorted(start):m["time"].searchsorted(end)]//DAY)
    w = s.old.weekly(tr,days)
    r.update(code=code,description=NAMES[code],over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in tr),
             positive_weeks=sum(t["net"]>0 for t in w),negative_weeks=sum(t["net"]<0 for t in w),
             week_count=len(w),median_week=median(t["net"] for t in w),trail_updates=b.trail_updates)
    return r,b,w


def restarts(m,data,code,days,horizons):
    """All positions settle within a broker day. One simulation per start suffices."""
    rows = []
    for i,d in enumerate(days[:len(days)-min(horizons)+1]):
        last = days[min(i+max(horizons),len(days))-1]
        r,b = replay(m,data,code,d*DAY,(last+1)*DAY)
        values,counts = Counter(),Counter()
        for t in b.ledger:
            values[t["closed"]//DAY] += t["usd"]
            counts[t["closed"]//DAY] += 1
        balance,n,hit = 1000.,0,None
        for j,day in enumerate(days[i:i+max(horizons)],1):
            balance += values[day]
            n += counts[day]
            if hit is None and balance>=1025-1e-8:
                hit = j
            if j in horizons:
                phase = "late" if d*DAY>=JULY else "early" if day*DAY<JULY else "cross"
                rows.append(dict(code=code,sessions=j,ordinal=i,phase=phase,first=s.day_label(d),
                                 last=s.day_label(day),closed=n,end_usd=round(balance,6),first25=hit))
        require(abs(balance-r["balance"])<1e-5,"Endpoint mismatch")
    return rows


def select():
    st = engine(s.old.risk.load_extension()[0],JULY)
    m,data = st.f.m,prepare(st)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==106 and (days[-1]+1)*DAY<=JULY,"Early cut")
    early,ranks,starts = [],[],[]
    for code in NAMES:
        base,stress = [measure(m,data,code,phase,EXT_START,JULY,cost=cost)[0]
                       for phase,cost in (("early",1),("early_stress",2))]
        early.extend([base,stress])
        five = restarts(m,data,code,days,(5,))
        starts.extend(five)
        net = [t["end_usd"]-1000 for t in five]
        positive = sum(x>0 for x in net)
        eligible = (code!="S06" and base["closed"]>=60 and positive*2>len(net) and
                    all(t["net_usd"]>0 and t["equity_drawdown_pct"]<20 for t in (base,stress)))
        ranks.append(dict(code=code,trades=base["closed"],net=base["net_usd"],stress=stress["net_usd"],
                          dd=base["equity_drawdown_pct"],stress_dd=stress["equity_drawdown_pct"],
                          positive=positive,total=len(five),median=round(median(net),6),
                          at_least_25=sum(x>=25 for x in net),eligible=eligible))
        print("Early",code,flush=True)
    pick = max((t for t in ranks if t["eligible"]),default=ranks[0],
               key=lambda t:(t["at_least_25"],t["positive"],t["median"],t["stress"]))
    for r in ranks:
        r["selected"] = r is pick
    save("early",early)
    save("early-starts",starts)
    save("selection",ranks)
    print("Choice",pick,flush=True)


def rolling(batch=0,total=1):
    require(0<=batch<total<=len(NAMES),"Batch split")
    st = engine(s.old.risk.load_extension()[0],EXT_END)
    m,data = st.f.m,prepare(st)
    days = np.unique(m["time"]//DAY).tolist()
    require(len(days)==231,"Candle coverage")
    for code in list(NAMES)[batch::total]:
        records = restarts(m,data,code,days,(5,10,20))
        require(len(records)==661,"Missing short restart")
        save("windows-"+code,records,PARTS)
        print("Finished",code,flush=True)


def selected():
    picked = [r["code"] for r in read("selection",DOC) if r["selected"]=="True"]
    require(len(picked)==1,"Need frozen selection")
    return picked[0]


def candles():
    selected()
    import m1_execution_2025 as past
    from m1_quality import january,JAN
    refs = {r["phase"]:r for r in read("candles",s.DOC) if r["code"]=="S06"}
    bars = s.old.risk.load_extension()[0]
    st = engine(bars,EXT_END)
    m,data = st.f.m,prepare(st)
    early = prepare(engine(bars,JULY))
    skip = {label(x)//DAY for x in ("2026-03-18","2026-03-19")}
    rows,trades,weeks,blocks = [],[],[],[]
    days = np.unique(m["time"]//DAY).tolist()
    for code,(args,stream) in data.items():
        prior,plans = early[code]
        require({i:p for i,p in stream.items() if m["time"][i]<JULY}==plans and
                all({t for t in args[j] if t<JULY}==prior[j] for j in (2,3)),
                "Later prices changed earlier plans")
        for phase,opts in (*COSTS,("omit",dict(omit=skip)),("late",{})):
            r,b,w = measure(m,data,code,phase,JULY if phase=="late" else EXT_START,EXT_END,**opts)
            if code=="S06":
                assert_control(r,refs[phase])
            rows.append(r)
            if phase=="base":
                trades.extend(ledger_entries(b.case,b,code=code))
                weeks.extend(dict(code=code,**t) for t in w)
                balance = 1000.
                for j in range(0,len(days),5):
                    block = days[j:j+5]
                    tr = [t for t in b.ledger if t["closed"]//DAY in block]
                    net = sum(t["usd"] for t in tr)
                    blocks.append(dict(code=code,first=s.day_label(block[0]),last=s.day_label(block[-1]),
                        sessions=len(block),closed=len(tr),opening=round(balance,6),
                        net=round(net,6),return_pct=round(100*net/balance,6),balance=round(balance+net,6)))
                    balance += net
                require(abs(balance-r["balance"])<1e-5,"Continuous totals")
                print(code,r["net_usd"],r["equity_drawdown_pct"],r["closed"],flush=True)
    earlier = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    for phase,study,a,z in (("older",earlier,past.START,past.END),("jan",january(bars),JAN,EXT_START)):
        inputs = prepare(study)
        for code in NAMES:
            r,_,_ = measure(study.f.m,inputs,code,phase,a,z)
            if code=="S06":
                assert_control(r,refs[phase])
            rows.append(r)
    for file,records in (("candles",rows),("trades",trades),("weekly",weeks),("blocks",blocks)):
        save(file,records)


def ticks():
    selected()
    bars,tape,coverage,_ = history()
    require(len(tape)==6416280 and len(coverage)==15,"Changed quote archive")
    st,clock = engine(bars,FINAL),QuoteClock(tape)
    data,m = prepare(st),st.f.m
    ref = {(r["phase"],int(r["check_ms"]),int(r["wire_ms"])):r for r in read("ticks",prev.DOC)
           if r["code"]=="S06" and r["policy"]=="E0"}
    runs = [("all",TICK_START,FINAL,pre,wire,0,1) for pre,wire in prev.GRID]
    runs.extend([("second",TICK_START,FINAL,*prev.MAIN,150,1),("stress",TICK_START,FINAL,*prev.MAIN,0,2),
                 ("prior",TICK_START,END,*prev.MAIN,0,1),("recent",END,FINAL,*prev.MAIN,0,1)])
    rows,trades,orders = [],[],[]
    for code in NAMES:
        for phase,a,z,pre,wire,extra,cost in runs:
            r,b,_ = measure(m,data,code,phase,a,z,clock=clock,pre=pre,wire=wire,extra=extra,cost=cost)
            require(all(q["status"]!="submitted" for q in b.requests) and
                    sum(q["status"]=="filled" for q in b.requests)==r["closed"] and
                    all(q["book_pct"]<=3.0000001 and q["projected"]>=-3.0000001 and
                        q["planned_pct"]<=q["tier"]+1e-7 and not(q["added"] and q["refresh"])
                        for q in b.requests),"Quote request or budget")
            if code=="S06":
                assert_control(r,ref[phase,pre,wire])
            r.update(check_ms=pre,wire_ms=wire,recheck_ms=extra,
                     refresh_fills=sum(t["refreshed"] for t in b.ledger))
            rows.append(r)
            if phase!="all" or (pre,wire) in (prev.MAIN,(0,0)):
                scenario = ("both" if pre else "instant") if phase=="all" else phase
                trades.extend(ledger_entries(b.case,b,code=code,scenario=scenario))
                orders.extend(dict(code=code,scenario=scenario,**q) for q in b.requests)
        print("Checked",code,flush=True)
    save("ticks",rows)
    save("tick-trades",trades)
    save("requests",orders)


def sensitivity():
    """Exploratory checks on the early pick and the strongest continuous candle run."""
    focus = ("S06","P11","P12")
    bars,tape,coverage,_ = history()
    st,clock = engine(bars,FINAL),QuoteClock(tape)
    data,m = prepare(st),st.f.m
    misses,windows = [],[]
    for code in focus:
        for date in [r["date"] for r in coverage]:
            r,b = replay(m,data,code,TICK_START,FINAL,clock=clock,pre=150,wire=250,
                         omit={label(date)//DAY})
            misses.append(dict(code=code,removed=date,net=r["net_usd"],trades=r["closed"]))
        for i in range(len(coverage)-4):
            first,last = coverage[i]["date"],coverage[i+4]["date"]
            r,b = replay(m,data,code,label(first),label(last)+DAY,clock=clock,pre=150,wire=250)
            windows.append(dict(code=code,first=first,last=last,net=r["net_usd"],trades=r["closed"]))
    save("omit-quote-day",misses)
    save("quote-starts",windows)
    st = engine(s.old.risk.load_extension()[0],EXT_END)
    data,m = prepare(st),st.f.m
    days = np.unique(m["time"]//DAY).tolist()
    rows,audits = [],[]
    for code in focus:
        for d,e in zip(days,days[4:]):
            r,b = replay(m,data,code,d*DAY,(e+1)*DAY,cost=2)
            rows.append(dict(code=code,first=s.day_label(d),last=s.day_label(e),
                             net=r["net_usd"],trades=r["closed"]))
        records = read("windows-"+code,PARTS)
        for n in (5,10,20):
            sub = sorted([t for t in records if int(t["sessions"])==n],key=lambda t:float(t["end_usd"]))
            for t in (sub[0],sub[len(sub)//2],sub[-1]):
                r,b = replay(m,data,code,label(t["first"]),label(t["last"])+DAY)
                require(abs(float(t["end_usd"])-r["balance"])<1e-5 and int(t["closed"])==r["closed"],
                        "Rechecked endpoint mismatch")
                audits.append(dict(**t,rechecked=r["balance"]))
    save("stress-starts",rows)
    save("audit",audits)


def window_stats():
    records = [r for code in NAMES for r in read("windows-"+code,PARTS)]
    require(len(records)==8593,"Window count")
    require(read("early-starts",DOC)==[t for t in records if t["phase"]=="early" and
            t["sessions"]=="5"],"Truncation mismatch")
    old = [t for t in read("windows",s.DOC) if t["code"]=="S06"]
    ref = [t for t in records if t["code"]=="S06"]
    require(len(ref)==len(old) and all(all(a[k]==v for k,v in b.items())
            for a,b in zip(ref,old)),"Changed baseline windows")
    save("windows",records)
    output={}
    for phase in ("early","late","all"):
        for n in (5,10,20):
            for code in NAMES:
                group = [t for t in records if t["code"]==code and int(t["sessions"])==n and
                         (phase=="all" or t["phase"]==phase)]
                net = {(t["first"],t["last"]):round(float(t["end_usd"])-1000,6) for t in group}
                if code=="S06":
                    anchor=net
                require(len(net)==len(group)=={"early":107,"late":126,"all":232}[phase]-n
                        and net.keys()==anchor.keys(),"Unmatched calendar")
                x=list(net.values())
                hits=[int(t["first25"]) for t in group if t["first25"]]
                output[code,phase,n]=dict(code=code,phase=phase,sessions=n,total=len(net),
                    positive=sum(v>0 for v in x),negative=sum(v<0 for v in x),flat=x.count(0),
                    median=round(median(x),6),worst=min(x),best=max(x),at_least_25=sum(v>=25 for v in x),
                    hit_25_by_close=len(hits),median_sessions_if_hit=median(hits) if hits else "",
                    ahead=sum(v>anchor[k] for k,v in net.items()),
                    behind=sum(v<anchor[k] for k,v in net.items()),
                    median_delta=round(median(v-anchor[k] for k,v in net.items()),6))
    save("horizons",list(output.values()))
    return output


def report():
    from m1_pace_dashboard import build
    choice = selected()
    h = window_stats()
    candles = {(t["code"],t["phase"]):t for t in read("candles",DOC)}
    ticks = read("ticks",DOC)
    require(len(candles)==91 and len(ticks)==260,"Scenario count")
    blocks = read("blocks",DOC)
    summary = []
    for code,desc in NAMES.items():
        base,stress,late,wide,omit = [candles[code,p] for p in ("base","stress","late","wide","omit")]
        w,v = h[code,"late",5],h["S06","late",5]
        checks = {k:w[k]>v[k] for k in ("positive","median","at_least_25")}
        checks.update(late_profit=float(late["net_usd"])>float(candles["S06","late"]["net_usd"]),
                      ten=h[code,"late",10]["positive"]*2>h[code,"late",10]["total"],
                      twenty=h[code,"late",20]["positive"]*2>h[code,"late",20]["total"],
                      weeks=int(base["positive_weeks"])>int(base["negative_weeks"]),
                      net=all(float(t["net_usd"])>0 for t in (base,stress,wide,omit)),
                      drawdown=max(float(t["equity_drawdown_pct"]) for t in (base,stress))<20)
        candle_pass = all(checks.values())
        grid = {(int(t["check_ms"]),int(t["wire_ms"])):t for t in ticks
                if t["code"]==code and t["phase"]=="all"}
        others = {t["phase"]:t for t in ticks if t["code"]==code and t["phase"]!="all"}
        require(set(grid)==set(prev.GRID) and len(others)==4,"Timing coverage")
        main = grid[prev.MAIN]
        checks.update(fills=int(main["closed"])>=20,instant=float(grid[0,0]["net_usd"])>0,
                      combined=float(main["net_usd"])>0)
        checks.update({"quote_"+k:float(x["net_usd"])>0 for k,x in others.items()})
        b = [t for t in blocks if t["code"]==code and t["sessions"]=="5"]
        row = dict(code=code,description=desc,selected=code==choice,passed=all(checks.values()),
                   candle_pass=candle_pass,failed=" ".join(k for k,ok in checks.items() if not ok),
                   base_net=base["net_usd"],dd_pct=base["equity_drawdown_pct"],trades=base["closed"],
                   positive_weeks=base["positive_weeks"],negative_weeks=base["negative_weeks"],
                   stress_net=stress["net_usd"],stress_dd=stress["equity_drawdown_pct"],
                   late_net=late["net_usd"],wide_net=wide["net_usd"],omit_net=omit["net_usd"],
                   quote_net=main["net_usd"],fills=main["closed"],recheck_net=others["second"]["net_usd"],
                   quote_stress=others["stress"]["net_usd"],quote_prior=others["prior"]["net_usd"],
                   quote_recent=others["recent"]["net_usd"],instant_net=grid[0,0]["net_usd"],
                   timings_positive=sum(float(r["net_usd"])>0 for r in grid.values()),
                   positive_blocks=sum(float(t["net"])>0 for t in b),full_blocks=len(b),
                   median_block_pct=round(median(float(t["return_pct"]) for t in b),6))
        for phase in ("early","late","all"):
            for n in (5,10,20):
                for k in ("median","positive","total","worst","at_least_25"):
                    row[f"{phase}_{n}_{k}"] = h[code,phase,n][k]
        summary.append(row)
    save("summary",summary)
    build()
    print("Early pick",choice,"candle passes",sum(x["candle_pass"] for x in summary),
          "all passes",sum(x["passed"] for x in summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = ("select","rolling","candles","ticks","report","sensitivity","months")
    parser.add_argument("--part",choices=(*tasks,"all"),default="all")
    parser.add_argument("--batch",nargs=2,type=int,default=(0,1),metavar=("NUMBER","TOTAL"))
    opts = parser.parse_args()
    if opts.part!="rolling" and opts.batch!=(0,1):
        parser.error("--batch needs --part rolling")
    for task in tasks:
        if opts.part in (task,"all"):
            if task=="rolling":
                rolling(*opts.batch)
            elif task=="months":
                import m1_pace_months
                m1_pace_months.main()
            else:
                globals()[task]()


if __name__=="__main__":
    main()
