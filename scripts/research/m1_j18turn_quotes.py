"""Offline audit of J18 position sizes on archived gold bid/ask quotes."""
from collections import Counter
from pathlib import Path
import csv
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_j18turn as model
import m1_j18size_quotes as old
from m1_j18guard_quotes import audit_stop, summarize
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import branch, breakdown, trailing

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
CONTROL = ("J18-P35","F48-P35","F120-P35","A120-P35")
TESTS = ("C04-P35","T48-P35","T120-P35")


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    require(rows,"Empty quote export "+name)
    save(name,[fields|r for r in rows],DOC)


def check_controls(rows):
    refs = {(t["code"],t["scenario"],t["sample"]):t for name in ("fixed","delay")
            for t in read(name,old.DOC) if t["code"] in CONTROL}
    require(len(refs)==520,"Previous models missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete comparison")

def compare(rows,ledgers,labels,details,pairs):
    """Split the difference from C04 into like-for-like size changes and other effects."""
    base = {t["opened"]:t for t in ledgers["C04-P35"]}
    base_result = rows["C04-P35"]
    for code in TESTS[1:]:
        t = rows[code]
        sample,mode = t["sample"],t["scenario"]
        metrics = Counter()
        for x in ledgers[code]:
            if x["ceiling"]<=4+EPS:
                continue
            label = labels[code][stamp(x["opened"])]
            require(label in ("turn","spike","break"),"Invalid reason to increase exposure")
            actual = x["gross_at_order"]>4+EPS
            y = base.get(x["opened"])
            shared = y is not None and all(x[k]==y[k] for k in (
                "side","entry_ms","entry","original_sl","tp","closed","exit","reason"))
            metrics["raised"] += 1
            metrics["above4"] += int(actual)
            metrics["wins"] += int(x["usd"]>0)
            metrics["raised_net"] += x["usd"]
            metrics[label+"_trades"] += 1
            metrics[label+"_net"] += x["usd"]
            if shared:
                metrics["shared"] += 1
                metrics["increment"] += x["usd"]-y["usd"]
            details.append(dict(scenario=mode,sample=sample,code=code,opened=stamp(x["opened"]),
                         closed=stamp(x["closed"]),side=x["side"],label=label,branch=x["branch"],
                         entry=x["entry"],exit=x["exit"],reason=x["reason"],ceiling=x["ceiling"],
                         gross=x["gross_at_order"],above4=actual,lots=x["lots"],usd=x["usd"],
                         same_prices=shared,c04_lots=y["lots"] if shared else None,
                         c04_usd=y["usd"] if shared else None,increment=x["usd"]-y["usd"] if shared else None))
        delta = round(t["net"]-base_result["net"],6)
        fixed = rows["F"+code[1:]]
        require(metrics["above4"]==sum(x["gross_at_order"]>4+EPS for x in ledgers[code]),
                "Unexplained excess exposure")
        fields = ("raised","above4","wins","raised_net","turn_trades","turn_net","spike_trades",
                  "spike_net","break_trades","break_net","shared","increment")
        pairs.append(dict(scenario=mode,sample=sample,code=code,
                          **{k:round(metrics[k],6) for k in fields},net=t["net"],c04=base_result["net"],
                          delta=delta,other=round(delta-metrics["increment"],6),
                          dd_pct=t["dd_pct"],c04_dd_pct=base_result["dd_pct"],
                          ahead=delta>0,lower_dd=t["dd_pct"]<base_result["dd_pct"],
                          joint=delta>0 and t["dd_pct"]<base_result["dd_pct"],
                          fixed_net=fixed["net"],fixed_dd_pct=fixed["dd_pct"],
                          joint_fixed=t["net"]>fixed["net"] and t["dd_pct"]<fixed["dd_pct"]))


def verify_rule(m,minute,b,ctx,s,cost,basis,peak,cap,label):
    """Recalculate the exposure decision from the last 15 completed M1 candles."""
    j = int(m["time"].searchsorted(minute))
    require(j>=15 and m["time"][j]==minute and m["time"][j-15]==minute-900,
            "Quote signal has gaps")
    def top(k):
        return s*(m["high"][k] if s>0 else m["low"][k])
    def low(k):
        return s*(m["low"][k] if s>0 else m["high"][k])
    def tr(k):
        prior = s*m["close"][k-1]
        return max(top(k),prior)-min(low(k),prior)
    close = s*m["close"][j-1]
    lower = min(low(k) for k in range(j-3,j))
    upper = max(top(k) for k in range(j-3,j))
    ref_high = max(top(k) for k in range(j-15,j-3))
    ref_low = min(low(k) for k in range(j-15,j-3))
    spike = max(tr(k) for k in range(j-6,j-1))
    rule,eps = b.rule,model.EPS
    cap0,label0 = 4.,"normal"
    if (basis<=.96*peak+eps or ctx.atr+eps<1.5*cost or ctx.ratio>1.5+eps
            or tr(j-1)+eps>=2.4*ctx.atr):
        cap0,label0 = 2.,"protect"
    elif (ctx.atr+eps>=rule.minimum*cost and close>s*m["open"][j-1] and
          upper-lower>eps and (close-lower)/(upper-lower)+eps>=rule.location):
        if spike+eps>=2.4*ctx.atr and close>top(j-2):
            cap0,label0 = b.limit,"spike"
        elif rule.mode in ("turn","both") and lower<=ref_low and close>ref_low:
            cap0,label0 = b.limit,"turn"
        elif rule.mode in ("break","both") and close>ref_high and ctx.m5==s:
            cap0,label0 = b.limit,"break"
    require((cap,label)==(cap0,label0),"Reconstructed quote sizing trigger changed")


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
    if b.blend:
        label = branch(b.blend,ctx,s,cost)
        require(label==t["branch"] and t["trail_eligible"]==trailing(b.blend,label),
                "Decision-time branch changed")
    else:
        require(not t["trail_eligible"] and t["original_sl"]==t["sl"],"U04 stop changed")
    basis = t["basis"]
    expected,assigned = model.setting(b.rule,b.limit,ctx,s,cost,basis,t["order_peak"])
    require(t["pattern"]==assigned and t["factor"]==1. and t["ceiling"]==expected and
            (expected is None or t["gross_at_order"]<=expected+EPS),"Exposure ceiling mismatch")
    if code in CONTROL:
        old.verify_rule(b,ctx,s,cost,basis,t["order_peak"],expected)
    else:
        verify_rule(m,t["opened"],b,ctx,s,cost,basis,t["order_peak"],expected,assigned)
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
    audit_stop(b,clock,trades)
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
    require(len(set(codes))==len(codes)==7 and set(codes)==set((*CONTROL,*TESTS)),"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    fixed,delay,trades,decisions,risk,events = [],[],[],[],[],[]

    details,pairs = [],[]

    def replay(mode,sample,opts):
        outcomes,ledgers,labels = {},{},{}
        for code in codes:
            r,b,assigned = trial(data,clock,code,mode,sample,opts,risk,events)
            outcomes[code],ledgers[code],labels[code] = r,b.ledger,assigned
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
                trades.extend(dict(t,scenario=mode,code=code,quote_label=assigned[stamp(t["opened"])],
                                   opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                decisions.extend(dict(scenario=mode,code=code,**event) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

        compare(outcomes,ledgers,labels,details,pairs)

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
    require(len(delay)==896 and len(fixed)==14 and
            len({(r["scenario"],r["sample"],r["code"]) for r in rows})==len(risk)==910,
            "Incomplete quote matrix")
    check_controls(rows)
    require(len(pairs)==260,"Incomplete increment comparison")
    export("matched",pairs)
    if details:
        export("exposure",details)
    else:
        with (DOC/"exposure.csv").open("w",newline="",encoding="utf8") as f:
            csv.writer(f).writerow(("scenario","sample","code","opened","closed","side","label","branch",
                                    "entry","exit","reason","ceiling","gross","above4","lots","usd",
                                    "same_prices","c04_lots","c04_usd","increment"))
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
    print("Matched 520 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
