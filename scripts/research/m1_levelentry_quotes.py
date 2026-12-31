"""Paired level-entry replay on the saved 15-session MT5 quotation archive."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_levelentry as model
from m1_ueadaptive_quotes import DOC as PRIOR, audit_fill
from m1_entryguard_quotes import audit_context
from m1_j18size_quotes import risk_audit
from m1_j18guard_quotes import audit_stop
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
ALL = (*FIXED,"jitter","jitter_stress")
PARENTS = {"LE0"+str(i):("UE48" if i==6 else "E03Q") for i in range(1,7)}
CONTROL = ("E03Q-P35","U04-P35","UE48-P35")
ROUTES = ("attack","defend","reduce")


def export(name,rows):
    keys = dict.fromkeys(k for r in rows for k in r)
    save(name,[keys|r for r in rows],DOC)


def check_controls(rows):
    """Compare every original field in all 390 archived control accounts."""
    key = lambda t:(t["code"],t["scenario"],str(t["sample"]))
    refs = {key(t):t for name in ("fixed","delay") for t in read(name,PRIOR) if t["code"] in CONTROL}
    require(len(refs)==390,"Previous control accounts missing")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop(key(t))
            for k,reference in r.items():
                require(("" if t[k] is None else str(t[k]))==reference,
                        f"Control mismatch {key(t)} {k}")
    require(not refs,"Incomplete control comparisons")


def compare(mode,sample,books,matched,details):
    """Separate omitted and new entries from changes on retained trades."""
    for child,parent in PARENTS.items():
        code,reference = child+"-P35",parent+"-P35"
        a,b = books[code],books[reference]
        tag = dict(code=code,parent=reference,scenario=mode,sample=sample)
        index = lambda book:{(t["opened"],t["side"]):t for t in book.ledger}
        left,right = index(a),index(b)
        shared = left.keys() & right.keys()
        require(all(left[k]["entry"]==right[k]["entry"] and left[k]["entry_ms"]==right[k]["entry_ms"]
                    for k in shared),"Entry timing changed on retained order")
        missed = [right[k] for k in sorted(right.keys()-shared)]
        extra = [left[k] for k in sorted(left.keys()-shared)]
        avoided = -sum(t["usd"] for t in missed if t["usd"]<0)
        forgone = sum(t["usd"] for t in missed if t["usd"]>0)
        new_net = sum(t["usd"] for t in extra)
        delta = sum(left[k]["usd"]-right[k]["usd"] for k in shared)
        net = sum(t["usd"] for t in a.ledger)
        ref_net = sum(t["usd"] for t in b.ledger)
        require(abs(net-ref_net-(avoided-forgone+new_net+delta))<1e-6,"Missing trade effects")
        matched.append(dict(**tag,trades=len(left),parent_trades=len(right),kept=len(shared),
                     skipped=len(missed),missed_winners=sum(t["usd"]>0 for t in missed),
                     missed_losers=sum(t["usd"]<0 for t in missed),new=len(extra),
                     loss_avoided=round(avoided,6),profit_missed=round(forgone,6),new_net=round(new_net,6),
                     kept_delta=round(delta,6),net=round(net,6),parent_net=round(ref_net,6),
                     delta=round(net-ref_net,6)))
        if sample:
            continue
        trace = {row["minute"]:row for row in a.trace}
        for k in sorted(left.keys()|right.keys()):
            x,y = left.get(k,{}),right.get(k,{})
            minute = stamp(k[0])
            details.append(dict(**tag,opened=minute,side=k[1],
                         status="kept" if x and y else "missed" if y else "new",
                         gate=trace.get(minute,{}).get("gate",""),lots=x.get("lots"),parent_lots=y.get("lots"),
                         route=x.get("route"),parent_route=y.get("route"),net=round(x.get("usd",0.),6),
                         parent_net=round(y.get("usd",0.),6),delta=round(x.get("usd",0.)-y.get("usd",0.),6),
                         **{z:(x or y)[z] for z in ("sweep","false_break","rejection","session","session_ok","opposing")}))

def check_flags(data):
    """Independently rebuild the frozen entry inputs from earlier bid candles."""
    m,sets = data
    _,plans,context = sets["U04"]
    eps = model.EPS
    indices = {int(v):i for i,v in enumerate(m["time"])}
    for i,p in plans.items():
        minute = int(m["time"][i])
        if not TICK_START<=minute<FINAL:
            continue
        ctx,side = context[minute],p.side
        hour = minute%model.DAY//3600
        block = minute//model.DAY*model.DAY+3600*(9 if hour<12 else 12 if hour<15 else 15)
        j = indices[block]
        require(i>=35 and j>=60 and j<=i and m["time"][j-60]==block-3600,
                "Missing completed minutes")
        floor = min(m["low"][i-35:i-5])
        roof = max(m["high"][i-35:i-5])
        lo = min(m["low"][j-60:j])
        hi = max(m["high"][j-60:j])
        close,body = m["close"][i-1],m["close"][i-1]-m["open"][i-1]
        atr = p.atr
        def detect(s):
            level = floor if s==1 else roof
            wick,failed,reject = False,False,False
            for n in range(i-5,i):
                a,b = s*(m["open"][n]-level),s*(m["close"][n]-level)
                z = s*((m["low"][n] if s==1 else m["high"][n])-level)
                wick |= z<=-.05*atr+eps and min(a,b)>=-eps
                failed |= n<i-1 and b<=-.05*atr+eps
                reject |= abs(z)<=.20*atr+eps and min(a,b)-z+eps>=.25*atr and b>=-eps
            return wick,failed,reject
        active,contrary = detect(side),detect(-side)
        back = side*(close-(floor if side>0 else roof))+eps>=.10*atr
        away = -side*(close-(roof if side>0 else floor))+eps>=.10*atr
        pattern = tuple(bool(x and side*body>eps and back) for x in active)
        session = close>hi if side>0 else close<lo
        session |= lo<=close<=hi and side*(close-.5*(hi+lo))>eps and side*body>eps and side in (ctx.m5,ctx.m15)
        f = ctx.levels
        against = bool(away and any(contrary))
        require(pattern==(f.sweep,f.false_break,f.rejection) and bool(session)==f.session_ok and
                against==f.opposing and (floor,roof,lo,hi)==(f.support,f.resistance,f.pre_low,f.pre_high),
                "Level context mismatch")
        allowed = [x and not against for x in pattern]+[session]+[(session or any(pattern)) and not against]*2
        require(all(model.accepts(k,f)==flag for k,flag in zip(PARENTS,allowed,strict=True)),
                "Filter mismatch")


def trial(data,clock,code,mode,sample,opts,risk,events):
    tag = dict(study="historical",scenario=mode,sample=sample,code=code)
    r,b = model.run(*data,code,TICK_START,FINAL,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(TICK_START<=t["opened"]<=t["closed"]<FINAL for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            abs(r["balance"]-1000-r["net"])<1e-5 and b.test_name==r["model"]==code.split("-")[0] and
            b.name==b.model==model.parent(b.test_name)==PARENTS.get(b.test_name,b.test_name) and
            b.initial==1000 and b.leverage==500 and not b.active and r["sessions"]==15,
            "Account or calendar mismatch")
    require(abs(b.slip-.10*opts["cost"])<EPS and abs(b.fee-.07*opts["cost"])<EPS,
            "Wrong fee or slippage")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    require({stamp(t) for t in b.filtered}=={x["minute"] for x in b.trace if x["gate"]=="entry_filter"},
            "Entry veto trace mismatch")
    for req in b.requests:
        if req["status"]=="filled":
            audit_fill(b,trades[req["minute"]],req,clock)
    audit_stop(b,clock,trades)
    over4 = []
    metrics = q.measure(b,opts,tag,over4)
    before = len(events)
    risk.append(risk_audit(b,tag,events,metrics))
    require(len(over4)==sum(max(t[k] for k in q.METRICS)>4+EPS for t in events[before:]),
            "Overrun count mismatch")
    require(sum(event["decision"]=="opened" for event in b.trace)==len(trades),"Missing entry trace")
    daily = Counter()
    for minute,t in trades.items():
        daily[minute[:10]] += t["usd"]
    routes = {}
    for route in ROUTES:
        part = [t for t in b.ledger if t["route"]==route]
        routes[route+"_trades"] = len(part)
        routes[route+"_net"] = round(sum(t["usd"] for t in part),6)
    require(sum(routes[k+"_trades"] for k in ROUTES)==r["trades"] and
            abs(sum(routes[k+"_net"] for k in ROUTES)-r["net"])<1e-5,"Route totals")
    row = {**tag,**r,**metrics,**routes,"model":b.test_name,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
           "trail_updates":b.trail_updates,"gross_limit":b.limit,"cost":opts["cost"],"slip":b.slip,"fee":b.fee,
           "best_day":max(daily,key=daily.get,default=""),"best_day_net":round(max(daily.values(),default=0.),6),
           "common_dates_net":round(sum(v for k,v in daily.items() if k<"2026-12-23"),6)}
    return row,b


def summarize(rows,codes):
    lookup = {(r["scenario"],r["sample"],r["code"]):r for r in rows}
    table = []
    for mode in ALL:
        for code in codes:
            g = [t for t in rows if t["scenario"]==mode and t["code"]==code]
            require(len(g)==(1 if mode in FIXED else 64),"Timing sample count")
            net = [r["net"] for r in g]
            dd = [r["dd_pct"] for r in g]
            other = {"main":"stress","stress":"main","jitter":"jitter_stress","jitter_stress":"jitter"}[mode]
            row = dict(scenario=mode,code=code,model=g[0]["model"],runs=len(g),
                positive=sum(x>0 for x in net),flat=net.count(0),median=round(median(net),6),
                worst=min(net),best=max(net),median_dd_pct=round(median(dd),6),worst_dd_pct=max(dd),
                median_trades=median(r["trades"] for r in g),no_trades=sum(not r["trades"] for r in g),
                median_active_sessions=median(r["active_sessions"] for r in g),
                max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                peak_gross=max(r["peak_gross"] for r in g),
                positive_both=sum(t["net"]>0 and lookup[other,t["sample"],code]["net"]>0 for t in g),
                positive_without_best_day=sum(t["net"]>t["best_day_net"]+EPS for t in g),
                median_common_dates_net=round(median(t["common_dates_net"] for t in g),6))
            for parent in CONTROL:
                label = parent.split("-")[0].lower()
                ref = [lookup[mode,t["sample"],parent] for t in g]
                diff = [t["net"]-r["net"] for t,r in zip(g,ref,strict=True)]
                lower = [t["dd_pct"]<r["dd_pct"] for t,r in zip(g,ref,strict=True)]
                row["ahead_"+label] = sum(x>0 for x in diff)
                row["lower_dd_"+label] = sum(lower)
                row["joint_"+label] = sum(x>0 and y for x,y in zip(diff,lower,strict=True))
                row["median_delta_"+label] = round(median(diff),6)
                row["ahead_both_"+label] = sum(x>0 and lookup[other,t["sample"],code]["net"]>
                                                lookup[other,t["sample"],parent]["net"] for x,t in zip(diff,g,strict=True))
            for route in ROUTES:
                for key in ("trades","net"):
                    field = route+"_"+key
                    row["median_"+field] = round(median(t[field] for t in g),6)
            table.append(row)
    return table


def main():
    start = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Trading SDK unexpectedly imported")
    codes = tuple(model.panel())
    require(len(codes)==9 and set(codes)==set(CONTROL)|{k+"-P35" for k in PARENTS},"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    audit_context(data)
    check_flags(data)
    fixed,delay,trades,decisions,risk,events = [],[],[],[],[],[]

    matched,details = [],[]

    def replay(mode,sample,opts):
        books = {}
        for code in codes:
            r,b = trial(data,clock,code,mode,sample,opts,risk,events)
            books[code] = b
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
                trades.extend(dict(t,scenario=mode,code=code,opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                decisions.extend(dict(event,scenario=mode,code=code) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

        compare(mode,sample,books,matched,details)

    for mode in FIXED:
        replay(mode,"",settings(mode))
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for draw,delays in schedules(minutes):
        timing = Schedule(delays,labels)
        for mode,setting in (("jitter","main"),("jitter_stress","stress")):
            replay(mode,draw,dict(**settings(setting),schedule=timing))
    rows = fixed+delay
    require(len({(r["scenario"],r["sample"],r["code"]) for r in rows})==len(risk)==len(codes)*130,
            "Incomplete quote matrix")
    require(len(matched)==130*len(PARENTS),"Incomplete comparison matrix")
    check_controls(rows)
    table = summarize(rows,codes)
    for name,records in (("fixed",fixed),("delay",delay),("trades",trades),("decisions",decisions),
                         ("matched",matched),("trade-effects",details),("risk",risk),("overruns",events),("summary",table)):
        export(name,records)
    for r in table:
        if r["scenario"].startswith("jitter"):
            print(r["code"],r["scenario"],r["positive"],r["median"],r["worst_dd_pct"],flush=True)
    print("Matched 390 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
