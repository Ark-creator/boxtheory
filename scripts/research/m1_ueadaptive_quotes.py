"""Paired adaptive replay on the saved 15-session MT5 quotation archive."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_ueadaptive as model
from m1_entryguard_quotes import audit_context
from m1_qualitysize_quotes import calculate
from m1_j18size_quotes import risk_audit
from m1_j18guard_quotes import audit_stop
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
ALL = (*FIXED,"jitter","jitter_stress")
LIMITS = {"E03Q":4.,"U04":None,"UEdef":4.,"UE48":4.8,"UE80":8.}
CONTROL = {code+"-P35":DOC.parent.parent/f"m1-{source_name}-mt5-2026-12-28"/"quotes"
           for code,source_name in (("U04","g15exit"),("E03Q","qexposure"))}
ROUTES = ("attack","defend","reduce")


def export(name,rows):
    keys = dict.fromkeys(k for r in rows for k in r)
    save(name,[keys|r for r in rows],DOC)


def check_controls(rows):
    refs = {(t["code"],t["scenario"],t["sample"]):t for code,doc in CONTROL.items()
            for name in ("fixed","delay") for t in read(name,doc) if t["code"]==code
            and t["scenario"] in ALL}
    require(len(refs)==260,"Previous control accounts missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete control comparisons")


def policy(name,ctx,s,cost,basis,peak):
    """Cross-check the switch from completed bars and state at submission."""
    if name=="U04":
        return "attack",1.,None
    eps = model.EPS
    hit = ctx.last_close>ctx.prior_high if s>0 else ctx.last_close<ctx.prior_low
    turning = ctx.fast*ctx.earlier<0 and min(abs(ctx.fast),abs(ctx.earlier))+eps>=.2
    require(ctx.atr+eps>=2*cost and ctx.ratio+eps<2. and
            (not turning or (s*ctx.body>0 and s*ctx.fast>0 and hit)),"Entry veto bypassed")
    factor = calculate("E03Q",ctx,s,cost,basis,peak)[-1]
    if name=="E03Q":
        return "defend",factor,4*factor
    dd = max(0.,1-basis/peak)+eps
    chop = ctx.turns>=10 and abs(ctx.efficiency)<=.20+eps
    quiet = ctx.atr+eps<3*cost
    against = s*ctx.hour<=-.20+eps
    follow = s*ctx.fast+eps>=.2 and s*ctx.body>0
    setup = chop or s*ctx.earlier<=-.2+eps or (hit and abs(ctx.hour)<=.20+eps)
    strong = (setup and follow and not (quiet or against) and s in (ctx.m5,ctx.m15,ctx.m30)
              and ctx.ratio<=1.5+eps and ctx.last_tr+eps<2.4*ctx.atr)
    if name in ("UE48","UE80") and strong and dd<.02:
        return "attack",1.,LIMITS[name]
    weak = quiet or against or (not follow and (chop or abs(ctx.hour)<=.1+eps))
    factor *= (1.,.75,.5,.25)[sum(dd>=x for x in (.02,.04,.06))]
    if weak:
        factor *= .5
    return ("reduce" if weak or dd>=.02 else "defend"),factor,4*factor


def audit_fill(b,t,req,clock):
    side,name = t["side"],b.name
    minute,ms = req["minute"],req["decision_ms"]
    price = q.replay_price(clock,minute,side,ms)
    other = q.replay_price(clock,minute,-side,ms)
    ask,spread = max(price,other),abs(price-other)
    require(req["quote"]==price and req["fill_quote"]==q.replay_price(clock,minute,side,req["arrival_ms"]),
            "Recorded order or fill price differs from replay")
    basis,cost = t["basis"],spread+2*b.slip+b.fee
    ctx = b.info[t["opened"]]
    route,factor,cap = policy(name,ctx,side,cost,basis,t["order_peak"])
    require(b.limit==LIMITS[name] and t["route"]==route and t["factor"]==factor and
            t["ceiling"]==cap and (cap is None or t["gross_at_order"]<=cap+EPS),"Route or cap")
    require(t["trail_eligible"]==b.wants_trail(t["opened"])==(route!="attack"),"Stop policy")
    used = round(t["gross_at_order"]*basis/ask-t["lots"],2)
    require(used>=0 and abs((used+t["lots"])*ask/basis-t["gross_at_order"])<EPS,"Open volume")
    unit = abs(price+side*b.slip-req["stop"])+b.slip+b.fee
    streak = req["streak"]
    raw = 1.75*(.5 if streak>=2 else .75 if streak else 2. if req["strong"] else 1.)
    tier = raw*factor
    if ctx.kind=="pullback" and ctx.atr+model.EPS<8*spread:
        tier *= .5
    if cap is not None:
        tier = min(tier,100*max(0.,cap*basis/ask-used)*unit/basis)
    require(abs(req["tier"]-tier)<EPS and abs(raw-t["original_tier"])<EPS and
            abs(tier-t["tier"])<EPS and abs(q.volume(basis*tier/100,unit)-t["lots"])<EPS,
            "Submitted lots or ticket risk")

def trial(data,clock,code,mode,sample,opts,risk,events):
    tag = dict(study="historical",scenario=mode,sample=sample,code=code)
    r,b = model.run(*data,code,TICK_START,FINAL,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(TICK_START<=t["opened"]<=t["closed"]<FINAL for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            abs(r["balance"]-1000-r["net"])<1e-5 and b.name==code.split("-")[0] and
            b.initial==1000 and b.leverage==500 and not b.active and r["sessions"]==15,
            "Account or calendar mismatch")
    require(abs(b.slip-.10*opts["cost"])<EPS and abs(b.fee-.07*opts["cost"])<EPS,
            "Wrong fee or slippage")
    trades = {stamp(t["opened"]):t for t in b.ledger}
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
    row = {**tag,**r,**metrics,**routes,"model":b.name,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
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
                max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                peak_gross=max(r["peak_gross"] for r in g),
                positive_both=sum(t["net"]>0 and lookup[other,t["sample"],code]["net"]>0 for t in g),
                positive_without_best_day=sum(t["net"]>t["best_day_net"]+EPS for t in g),
                median_common_dates_net=round(median(t["common_dates_net"] for t in g),6))
            for parent in (*CONTROL,"UEdef-P35"):
                label = parent.split("-")[0].lower()
                ref = [lookup[mode,t["sample"],parent] for t in g]
                diff = [t["net"]-r["net"] for t,r in zip(g,ref,strict=True)]
                lower = [t["dd_pct"]<r["dd_pct"] for t,r in zip(g,ref,strict=True)]
                row["ahead_"+label] = sum(x>0 for x in diff)
                row["lower_dd_"+label] = sum(lower)
                row["joint_"+label] = sum(x>0 and y for x,y in zip(diff,lower,strict=True))
                row["median_delta_"+label] = round(median(diff),6)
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
    require(len(codes)==len(LIMITS) and set(codes)=={k+"-P35" for k in LIMITS},"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    audit_context(data)
    fixed,delay,trades,decisions,risk,events = [],[],[],[],[],[]

    def replay(mode,sample,opts):
        for code in codes:
            r,b = trial(data,clock,code,mode,sample,opts,risk,events)
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
                trades.extend(dict(t,scenario=mode,code=code,opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                decisions.extend(dict(event,scenario=mode,code=code) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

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
    check_controls(rows)
    table = summarize(rows,codes)
    for name,records in (("fixed",fixed),("delay",delay),("trades",trades),("decisions",decisions),
                         ("risk",risk),("overruns",events),("summary",table)):
        export(name,records)
    for r in table:
        if r["scenario"].startswith("jitter"):
            print(r["code"],r["scenario"],r["positive"],r["median"],r["worst_dd_pct"],flush=True)
    print("Matched 260 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
