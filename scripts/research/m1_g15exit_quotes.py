"""Offline replay of G15D4 exposure limits and J18 trailing on recorded MT5 bid/ask."""
from collections import Counter
from pathlib import Path
import csv
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_g15exit as model
import m1_j18size_quotes as old
from m1_j18guard_quotes import DOC as GUARD, audit_stop, summarize
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import branch, breakdown, unpack

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
CONTROL = {"J18-P35":GUARD,"G15D4-P35":GUARD,"U04-P35":old.DOC,"F48-P35":old.DOC}
TESTS = ("G48-P35","GJ4-P35","GJ48-P35")
J18 = unpack("J18-P35")[0]
PAIRS = (("GJ4","G15D4"),("GJ48","G48"),("G48","G15D4"),("GJ48","GJ4"),
         ("GJ48","G15D4"),("GJ4","J18"),("GJ48","F48"),("G48","F48"))


def export(name,rows,empty_fields=None):
    if not rows:
        require(empty_fields,"Unexpected empty output")
        with (DOC/(name+".csv")).open("w",newline="",encoding="utf8") as f:
            csv.writer(f).writerow(empty_fields)
        return
    fields = dict.fromkeys(k for r in rows for k in r)
    save(name,[fields|r for r in rows],DOC)


def check_controls(rows):
    refs = {(t["code"],t["scenario"],t["sample"]):t for code,doc in CONTROL.items()
            for name in ("fixed","delay") for t in read(name,doc) if t["code"]==code
            and t["scenario"] in (*FIXED,"jitter","jitter_stress")}
    require(len(refs)==520,"Previous models missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete comparison")


def compare(rows,ledgers,pairs,changes):
    """Price exit changes on original lots, then apply lot changes at the new net per lot."""
    for new,old_name in PAIRS:
        code,parent = new+"-P35",old_name+"-P35"
        r,ref = rows[code],rows[parent]
        tag = dict(scenario=r["scenario"],sample=r["sample"],code=code,parent=parent)
        def identify(t):
            return (t["opened"],t["side"],t["entry_ms"],t["entry"],t["original_sl"],t["tp"])
        account = {identify(t):t for t in ledgers[code]}
        prior = {identify(t):t for t in ledgers[parent]}
        shared = account.keys()&prior.keys()
        exit_delta,size_delta,changed = 0.,0.,0
        for key in sorted(shared):
            a,b = account[key],prior[key]
            added = (a["usd"]/a["lots"]-b["usd"]/b["lots"])*b["lots"]
            size_delta += (a["lots"]-b["lots"])*a["usd"]/a["lots"]
            exit_delta += added
            if any(a[k]!=b[k] for k in ("closed","exit","reason")):
                changed += 1
                changes.append(dict(**tag,opened=stamp(a["opened"]),side=a["side"],entry=a["entry"],
                    closed=stamp(a["closed"]),parent_closed=stamp(b["closed"]),exit=a["exit"],
                    parent_exit=b["exit"],reason=a["reason"],parent_reason=b["reason"],
                    lots=a["lots"],parent_lots=b["lots"],exit_delta=round(added,8)))
        unmatched = sum(account[k]["usd"] for k in account.keys()-shared)
        unmatched -= sum(prior[k]["usd"] for k in prior.keys()-shared)
        delta = round(r["net"]-ref["net"],6)
        dd = round(r["dd_pct"]-ref["dd_pct"],6)
        require(abs(exit_delta+size_delta+unmatched-delta)<1e-5,"P&L decomposition mismatch")
        pairs.append(dict(**tag,net=r["net"],parent_net=ref["net"],delta=delta,
                          dd_pct=r["dd_pct"],parent_dd=ref["dd_pct"],dd_delta=dd,
                          ahead=delta>0,lower_dd=dd<0,joint=delta>0 and dd<0,
                          shared=len(shared),changed_exits=changed,exit_delta=round(exit_delta,8),
                          size_delta=round(size_delta,8),unmatched_delta=round(unmatched,8)))


def audit_fill(b,t,req,clock,code):
    """Rebuild gross and ticket limits, branch and trail eligibility at submission."""
    s,name = t["side"],code.split("-")[0]
    label = req["minute"]
    entry = q.replay_price(clock,label,s,req["decision_ms"])
    other = q.replay_price(clock,label,-s,req["decision_ms"])
    require(req["quote"]==entry and req["fill_quote"]==q.replay_price(clock,label,s,req["arrival_ms"]),
            "Recorded decision or arrival price mismatch")
    ctx = b.info[t["opened"]]
    ask = max(entry,other)
    spread = abs(entry-other)
    cost = spread+2*b.slip+b.fee
    basis = t["basis"]
    eps = model.EPS
    factor = 1.
    limit = None if name=="U04" else 4.8 if name in ("F48","G48","GJ48") else 4.
    if name.startswith("G"):
        require(ctx.atr+eps>=2*cost and ctx.ratio+eps<2.,"Protected entry veto")
        weak = ctx.m5!=s or (ctx.m15 if s==1 else ctx.m30)!=s
        noisy = ctx.atr+eps<3*cost or ctx.ratio>1.5+eps
        loss = basis<=.96*t["order_peak"]+eps
        factor = .5**sum((weak,noisy,loss))
    expected = limit*factor if limit else None
    require(t["factor"]==factor and b.limit==limit and t["ceiling"]==expected and
            (expected is None or t["gross_at_order"]<=expected+EPS),"Sizing rule changed")
    route = branch(J18,ctx,s,cost) if name!="U04" else "reference"
    selective = name in ("GJ4","GJ48","J18","F48")
    trail = name!="U04" and (not selective or route!="drive")
    require(t["branch"]==route and t["trail_eligible"]==b.wants_trail(t["opened"])==trail,
            "Trailing policy changed")
    prior = round(t["gross_at_order"]*basis/ask-t["lots"],2)
    require(prior>=0 and abs(ask*(prior+t["lots"])/basis-t["gross_at_order"])<EPS,
            "Existing volume mismatch")
    unit = abs(entry+s*b.slip-req["stop"])+b.slip+b.fee
    tier = t["original_tier"]*factor
    if ctx.kind=="pullback" and ctx.atr+eps<8*spread:
        tier *= .5
    if expected is not None:
        tier = min(tier,100*max(0.,expected*basis/ask-prior)*unit/basis)
    require(abs(tier-t["tier"])<EPS and abs(req["tier"]-tier)<EPS and
            abs(t["lots"]-q.volume(basis*tier/100,unit))<EPS,"Pre-fill volume mismatch")
    return route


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
            labels[req["minute"]] = audit_fill(b,trades[req["minute"]],req,clock,code)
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
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],"quote_gate_ratio":gates["condition"],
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

    changes,pairs = [],[]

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

        compare(outcomes,ledgers,pairs,changes)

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
    require(len(pairs)==130*len(PAIRS),"Incomplete pair set")
    export("matched",pairs)
    export("changed-exits",changes,("scenario","sample","code","parent","opened","side","entry",
                                    "closed","parent_closed","exit","parent_exit","reason",
                                    "parent_reason","lots","parent_lots","exit_delta"))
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
