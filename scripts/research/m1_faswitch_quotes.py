"""Offline audit of F120/A120 routing on archived gold bid/ask quotes."""
from collections import Counter
from pathlib import Path
import csv
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_faswitch as model
import m1_j18size_quotes as old
from m1_j18guard_quotes import summarize
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import branch, breakdown

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
CONTROL = ("J18-P35","F120-P35","A120-P35")
TESTS = ("M12-P35","M48-P35","D1-P35","D2-P35","D3-P35")


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    require(rows,"Empty quote export "+name)
    save(name,[fields|r for r in rows],DOC)


def check_controls(rows):
    refs = {(t["code"],t["scenario"],t["sample"]):t for name in ("fixed","delay")
            for t in read(name,old.DOC) if t["code"] in CONTROL}
    require(len(refs)==390,"Previous models missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete comparison")

def compare(rows,ledgers,routes,pairs):
    """Match against the two parent strategies and isolate identical price paths."""
    for code in TESTS:
        r = rows[code]
        key = dict(scenario=r["scenario"],sample=r["sample"],code=code)
        account = {t["opened"]:t for t in ledgers[code]}
        for label in sorted(set(t["pattern"] for t in account.values())):
            part = [t for t in account.values() if t["pattern"]==label]
            routes.append(dict(**key,pattern=label,trades=len(part),
                               first_opened=stamp(min(t["opened"] for t in part)),
                               last_opened=stamp(max(t["opened"] for t in part)),
                               buys=sum(t["side"]==1 for t in part),
                               wins=sum(t["usd"]>0 for t in part),
                               breakout_trades=sum(t["period"]==23 for t in part),
                               breakout_net=round(sum(t["usd"] for t in part if t["period"]==23),6),
                               above_four=sum(t["gross_at_order"]>4+EPS for t in part),
                               tightened=sum(t["sl"]!=t["original_sl"] for t in part),
                               net=round(sum(t["usd"] for t in part),6)))
        for parent in (*CONTROL,"M12-P35"):
            if parent==code:
                continue
            prior = {t["opened"]:t for t in ledgers[parent]}
            shared = set(account)&set(prior)
            fields = ("side","entry_ms","entry","original_sl","tp","closed","exit","reason")
            matched = [k for k in shared if all(account[k][n]==prior[k][n] for n in fields)]
            increment = sum(account[k]["usd"]-prior[k]["usd"] for k in matched)
            ref = rows[parent]
            delta = round(r["net"]-ref["net"],6)
            change = round(r["dd_pct"]-ref["dd_pct"],6)
            pairs.append(dict(**key,parent=parent,net=r["net"],parent_net=ref["net"],delta=delta,
                              dd_pct=r["dd_pct"],parent_dd=ref["dd_pct"],dd_delta=change,
                              ahead=delta>0,lower_dd=change<0,joint=delta>0 and change<0,
                              same_minute=len(shared),same_prices=len(matched),
                              size_delta=round(increment,6),other_delta=round(delta-increment,6)))


def trail_rule(t,code):
    label = t["pattern"]
    if code not in CONTROL and code!="D3-P35":
        extra = {"swing":(1.25,1.5),"trend":(2.,2.5),"guard":(1.,1.25)}
        if label in extra:
            return extra[label]
    return (None,None) if t["branch"]=="drive" else (1.75,2.)


def exposure(code,b,m,t,ctx,s,cost):
    """Independent check of the decision using only candles closed before the order."""
    name = code.split("-")[0]
    eps = model.EPS
    basis,peak = t["basis"],t["order_peak"]
    cap = {"J18":4.,"M48":4.8}.get(name,12.)
    require(b.limit==cap and b.name==name,"Policy identifier or size cap")
    if name in ("J18","F120"):
        return cap,"reference"
    votes = sum((ctx.m5==s,(ctx.m15 if s>0 else ctx.m30)==s,
                 s*ctx.efficiency+eps>=.20,s*ctx.fast+eps>=.20))
    guard = basis<=.96*peak+eps or ctx.ratio>1.5+eps or ctx.last_tr+eps>=2.4*ctx.atr
    costly = ctx.atr+eps<1.5*cost or ctx.ratio+eps>=2.
    if votes==0 or costly or basis<=.96*peak+eps:
        adaptive = 2.
    elif votes>=2 and not guard and ctx.atr+eps>=3*cost:
        adaptive = cap
    else:
        adaptive = 4.
    if name=="A120":
        return adaptive,"reference"
    require(not costly,"Signal passed through the entry veto")
    j = int(m["time"].searchsorted(t["opened"]))
    close = m["close"][j-1]
    body = s*(close-m["open"][j-1])
    breakout = t["period"]==23
    require(breakout==(ctx.kind=="breakout"),"Breakout flag changed")
    if breakout:
        hi,lo = m["high"][j-1],m["low"][j-1]
        progress = (close-lo if s>0 else hi-close)/(hi-lo) if hi>lo else 0.
        boundary = max(m["high"][j-31:j-1]) if s>0 else min(m["low"][j-31:j-1])
        require(name!="D1" and s*(close-boundary)>0 and body+eps>=.40*ctx.atr and
                progress+eps>=.75 and s*ctx.efficiency+eps>=.20 and ctx.m5==ctx.m15==s
                and not t["strong"],"Invalid additional breakout")
    if guard:
        return 2.,"guard"
    if breakout:
        return adaptive,"trend"
    if (ctx.turns>=10 and abs(ctx.efficiency)<=.20+eps and ctx.atr+eps>=3*cost and body>0):
        return (adaptive if name=="D2" else cap),"swing"
    return adaptive,"adaptive"


def audit_stop(book,clock,trades,code):
    stops = {k:t["original_sl"] for k,t in trades.items()}
    for change in book.moves:
        label = change["opened"]
        s,new,mark = change["side"],change["new"],change["price"]
        t = trades[label]
        trigger,space = trail_rule(t,code)
        unit = abs(t["entry"]-t["original_sl"])
        require((change["trigger"],change["distance"])==(trigger,space) and trigger and label<change["moved"]<=stamp(t["closed"]) and s==t["side"] and
                q.replay_price(clock,change["moved"],-s)==mark and change["old"]==stops[label] and
                s*(new-stops[label])>EPS and s*(new-t["entry"])+EPS>=book.slip+book.fee and
                s*(mark-t["entry"])+EPS>=trigger*unit and
                space*change["atr"]-EPS<=s*(mark-new)<=space*change["atr"]+.01+EPS and
                min(s*(mark-new),s*(t["tp"]-mark))>=.20-EPS,"Trailing movement")
        stops[label] = new
    require(len(book.moves)==book.trail_updates and
            all(t["sl"]==stops[k] for k,t in trades.items()),"Stop ledger mismatch")


def audit_fill(b,t,req,clock,code,m):
    s = t["side"]
    label = req["minute"]
    entry = q.replay_price(clock,label,s,req["decision_ms"])
    other = q.replay_price(clock,label,-s,req["decision_ms"])
    require(req["quote"]==entry and req["fill_quote"]==q.replay_price(clock,label,s,req["arrival_ms"]),
            "Recorded decision or arrival quote changed")
    ctx = b.info[t["opened"]]
    ask = max(entry,other)
    spread = abs(entry-other)
    cost = spread+2*b.slip+b.fee
    basis = t["basis"]
    expected,assigned = exposure(code,b,m,t,ctx,s,cost)
    require(t["pattern"]==assigned and t["factor"]==1. and t["ceiling"]==expected and
            t["gross_at_order"]<=expected+EPS,"Exposure ceiling mismatch")
    trigger,space = trail_rule(t,code)
    require(t["branch"]==branch(b.blend,ctx,s,cost) and
            t["trail_eligible"]==bool(trigger)==b.wants_trail(t["opened"]) and
            model.trail(assigned,t["branch"],b.name)==((trigger,space) if trigger else None),
            "Branch or trail selection")
    prior = round(t["gross_at_order"]*basis/ask-t["lots"],2)
    require(prior>=0 and abs(ask*(prior+t["lots"])/basis-t["gross_at_order"])<EPS,
            "Existing volume mismatch")
    unit = abs(entry+s*b.slip-req["stop"])+b.slip+b.fee
    tier = t["original_tier"]
    if ctx.kind=="pullback" and ctx.atr+model.EPS<8*spread:
        tier *= .5
    if expected is not None:
        tier = min(tier,100*max(0.,expected*basis/ask-prior)*unit/basis)
    require(abs(tier-t["tier"])<EPS and abs(req["tier"]-tier)<EPS and
            abs(t["lots"]-q.volume(basis*tier/100,unit))<EPS,
            "Pre-fill volume mismatch")
    return assigned


def trial(data,clock,code,mode,sample,opts,risk,events):
    tag = dict(study="historical",scenario=mode,sample=sample,code=code)
    r,b = model.run(*data,code,TICK_START,FINAL,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(TICK_START<=t["opened"]<=t["closed"]<FINAL for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            abs(r["balance"]-1000-r["net"])<1e-5 and
            b.initial==1000 and b.leverage==500 and not b.active and r["sessions"]==15,
            "Account or calendar mismatch")
    require(abs(b.slip-.10*opts["cost"])<EPS and abs(b.fee-.07*opts["cost"])<EPS,
            "Wrong fee or slippage")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    labels = {}
    for req in b.requests:
        if req["status"]=="filled":
            labels[req["minute"]] = audit_fill(b,trades[req["minute"]],req,clock,code,data[0])
    audit_stop(b,clock,trades,code)
    over4 = []
    metrics = q.measure(b,opts,tag,over4)
    before = len(events)
    risk.append(old.risk_audit(b,tag,events,metrics))
    require(len(over4)==sum(max(t[k] for k in q.METRICS)>4+EPS for t in events[before:]),
            "Overrun count mismatch")
    gates = Counter(event["gate"] for event in b.trace)
    require(sum(event["decision"]=="opened" for event in b.trace)==len(trades),"Missing entry trace")
    r.update(skipped_atr=b.skips["atr_cost"],skipped_market=b.skips["condition"],
             skipped_side=b.skips["confirmation"],discounted=sum(t["factor"]<1 for t in b.ledger),
             **breakdown(b.ledger))
    return {**tag,**r,**metrics,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],
            "eligible_trades":sum(b.wants_trail(t["opened"]) for t in b.ledger),
            "trail_updates":b.trail_updates,"gross_limit":b.limit,
            "cost":opts["cost"],"slip":b.slip,"fee":b.fee},b,labels


def main():
    start = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Trading SDK unexpectedly imported")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==8 and set(codes)==set((*CONTROL,*TESTS)),"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    fixed,delay,trades,decisions,risk,events = [],[],[],[],[],[]

    routes,pairs = [],[]

    def replay(mode,sample,opts):
        outcomes,ledgers = {},{}
        for code in codes:
            r,b,assigned = trial(data,clock,code,mode,sample,opts,risk,events)
            outcomes[code],ledgers[code] = r,b.ledger
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
                trades.extend(dict(t,scenario=mode,code=code,quote_label=assigned[stamp(t["opened"])],
                                   opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                decisions.extend(dict(scenario=mode,code=code,**event) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

        compare(outcomes,ledgers,routes,pairs)

    for mode in FIXED:
        replay(mode,"",settings(mode))
    export("fixed",fixed)
    export("trades",trades)
    export("decisions",decisions)
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for draw,delays in schedules(minutes):
        timing = Schedule(delays,labels)
        for mode,setting in (("jitter","main"),("jitter_stress","stress")):
            replay(mode,draw,dict(**settings(setting),schedule=timing))
        if draw%16==0:
            print("Completed schedule",draw,flush=True)
    rows = fixed+delay
    require(len(delay)==1024 and len(fixed)==16 and
            len({(r["scenario"],r["sample"],r["code"]) for r in rows})==len(risk)==1040,
            "Incomplete quote matrix")
    check_controls(rows)
    require(len(pairs)==2470,"Incomplete increment comparison")
    export("matched",pairs)
    export("routes",routes)
    table = summarize(rows,codes)
    export("delay",delay)
    export("historical-summary",table)
    export("risk",risk)
    if events:
        export("overruns",events)
    else:
        with (DOC/"overruns.csv").open("w",newline="",encoding="utf8") as f:
            csv.writer(f).writerow(("study","scenario","sample","code","opened","closed","side","reason",
                                    "lots","planned_pct","planned_book","transit_move","entry","original_sl",
                                    "exit","usd","ticket_fill","ticket_loss","open_fill","session_loss"))
    for r in table:
        if r["scenario"].startswith("jitter"):
            print(r["code"],r["scenario"],r["positive"],r["median"],r["worst_dd_pct"],flush=True)
    print("Matched 390 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
