"""Offline quote audits of fixed and adaptive gross limits on J18's frozen entries and exits."""
from collections import Counter
from pathlib import Path
import csv
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_j18size as model
from m1_j18guard_quotes import DOC as GUARD, audit_stop, summarize
from m1_lab import DAY, FINAL, ROOT, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import branch, breakdown, trailing

DOC = model.DOC/"quotes"
ATTRIBUTION = ROOT/"docs/research/m1-j18-attribution-mt5-2026-12-27"
EPS = q.EPS
FIXED = ("main","stress")
MODES = (*FIXED,"jitter","jitter_stress")


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    require(rows,"Empty quote export "+name)
    save(name,[fields|r for r in rows],DOC)


def check_controls(rows,original):
    # Reconcile all available pairs without relying on a recomputed benchmark.
    refs = {}
    for code,doc in (("U04-P35",q.DOC),("J18-P35",GUARD)):
        for name in ("fixed","delay"):
            for r in read(name,doc):
                if r["code"]==code and r["scenario"] in MODES:
                    refs[code,r["scenario"],r["sample"]] = r
    require(len(refs)==196,"Missing U04 or J18 controls")
    for t in read("comparison",ATTRIBUTION):
        if t["phase"]=="recorded" and t["experiment"]=="original_adaptive":
            refs[original,"main",""] = {key:t[key] for key in ("trades","net","dd_pct")}
    for t in read("delay",ATTRIBUTION):
        refs[original,"jitter",t["sample"]] = {"net":t["original_adaptive"]}
    require(len(refs)==261,"Missing original size checks")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened")
    for t in rows:
        key = t["code"],t["scenario"],str(t["sample"])
        if key in refs:
            r = refs.pop(key)
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields if k in r),
                    "Archived quote outcome changed "+str(key))
    require(not refs,"Incomplete comparison")


def risk_audit(b,tag,events,metrics):
    """Compare the frozen order budget with fill risk and actual closed losses."""
    fills = {t["minute"]:t for t in b.requests if t["status"]=="filled"}
    pnl,peak,over = Counter(),Counter(),Counter()
    for t in b.ledger:
        day = t["opened"]//DAY
        req = fills[stamp(t["opened"])]
        pnl[day] += t["usd"]
        values = dict(ticket_fill=req["fill_stop_pct"],ticket_loss=-t["realized_pct"],
                      open_fill=t["actual_open_pct"],session_loss=-100*pnl[day]/t["day_open"])
        for k,v in values.items():
            peak[k] = max(peak[k],v)
            limit = b.profile.ticket if k.startswith("ticket") else b.profile.book if k=="open_fill" else b.profile.daily
            over[k] += int(v>limit+EPS)
        if max(values["ticket_fill"],values["ticket_loss"])>3.5+EPS or max(values.values())>4+EPS:
            events.append(dict(**tag,opened=req["minute"],closed=stamp(t["closed"]),side=t["side"],
                               reason=t["reason"],lots=t["lots"],planned_pct=req["planned_pct"],
                               planned_book=req["book_pct"],transit_move=req["transit_move"],
                               entry=t["entry"],original_sl=t["original_sl"],exit=t["exit"],
                               usd=t["usd"],**values))
    require(all(abs(v-metrics["max_"+k])<EPS for k,v in peak.items()),"Loss or fill risk mismatch")
    return dict(**tag,trades=len(b.ledger),**{"max_"+k:metrics["max_"+k] for k in q.METRICS},
                over35_ticket_loss=over["ticket_loss"],over35_ticket_fill=over["ticket_fill"],
                over4_open_fill=over["open_fill"],over4_session_loss=over["session_loss"])

def compare_sizes(rows):
    """Match each adaptive order limit with the same fixed maximum, quotes and delays."""
    index = {(t["scenario"],t["sample"],t["code"]):t for t in rows}
    pairs = []
    for t in rows:
        if not t["code"].startswith("A"):
            continue
        code = "F"+t["code"][1:]
        fixed = index[t["scenario"],t["sample"],code]
        net = t["net"]-fixed["net"]
        dd = t["dd_pct"]-fixed["dd_pct"]
        pairs.append(dict(scenario=t["scenario"],sample=t["sample"],code=t["code"],fixed=code,
                         net=t["net"],fixed_net=fixed["net"],delta=round(net,6),
                         dd_pct=t["dd_pct"],fixed_dd_pct=fixed["dd_pct"],dd_delta=round(dd,6),
                         ahead=net>0,lower_dd=dd<0,joint=net>0 and dd<0))
    require(len(pairs)==390,"Incomplete comparison against fixed limits")
    export("matched",pairs)


def verify_rule(b,ctx,s,cost,basis,peak,cap):
    """Rebuild the tier from closed candles, account state and estimated friction."""
    rule = b.rule
    if rule is None:
        require(cap==b.limit,"Fixed maximum changed")
        return
    eps = model.EPS
    votes = sum((ctx.m5==s,(ctx.m15 if s>0 else ctx.m30)==s,
                 s*ctx.efficiency+eps>=.2,s*ctx.fast+eps>=.2))
    brake = rule.brake/100
    if not votes or ctx.ratio+eps>=2 or ctx.atr+eps<1.5*cost or basis<=peak*(1-brake)+eps:
        wanted = 2.
    elif (votes>=rule.votes and ctx.atr+eps>=rule.minimum*cost and ctx.ratio<=1.5+eps
          and ctx.last_tr+eps<2.4*ctx.atr):
        wanted = b.limit
    else:
        wanted = 4.
    require(cap==wanted,"Closed candle and account state selected the wrong size")


def audit_fill(b,t,req,clock):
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
    expected = model.ceiling(b.rule,b.limit,ctx,s,cost,basis,t["order_peak"])
    require(t["factor"]==1. and t["ceiling"]==expected and
            (expected is None or t["gross_at_order"]<=expected+EPS),"Exposure ceiling mismatch")
    verify_rule(b,ctx,s,cost,basis,t["order_peak"],expected)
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
    gates = Counter(event["gate"] for event in b.trace)
    require(sum(event["decision"]=="opened" for event in b.trace)==len(trades),"Missing entry trace")
    r.update(skipped_atr=b.skips["atr_cost"],skipped_market=b.skips["condition"],
             skipped_side=b.skips["confirmation"],discounted=sum(t["factor"]<1 for t in b.ledger),
             **breakdown(b.ledger))
    return {**tag,**r,**metrics,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],
            "eligible_trades":sum(b.wants_trail(t["opened"]) for t in b.ledger),
            "trail_updates":b.trail_updates,"gross_limit":b.limit,
            "cost":opts["cost"],"slip":b.slip,"fee":b.fee},b


def main():
    start = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Trading SDK unexpectedly imported")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==9,"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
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
                decisions.extend(dict(scenario=mode,code=code,**event) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

    for mode in FIXED:
        replay(mode,"",settings(mode))
    export("fixed",fixed)
    export("trades",trades)
    export("decisions",decisions)
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for draw,pairs in schedules(minutes):
        timing = Schedule(pairs,labels)
        for mode,setting in (("jitter","main"),("jitter_stress","stress")):
            replay(mode,draw,dict(**settings(setting),schedule=timing))
        if draw%16==0:
            print("Completed schedule",draw,flush=True)
    rows = fixed+delay
    require(len(delay)==1152 and len(fixed)==18 and
            len({(r["scenario"],r["sample"],r["code"]) for r in rows})==len(risk)==1170,
            "Incomplete quote matrix")
    check_controls(rows,"JU-P35")
    compare_sizes(rows)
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
    print("Matched 261 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
