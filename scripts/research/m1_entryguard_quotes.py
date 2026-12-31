"""Offline audit of G15D4 signal vetoes and J18 trailing on recorded MT5 bid/ask."""
from collections import Counter
from pathlib import Path
from statistics import median
import csv
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import m1_entryguard as model
import m1_g15exit_quotes as baseline
import m1_j18size_quotes as old
from m1_j18guard_quotes import audit_stop
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import breakdown

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
CONTROL = ("G15D4-P35","GJ4-P35")
TESTS = tuple(f"E0{i}-P35" for i in range(1,6))
PAIRS = tuple((f"E0{k}","G15D4") for k in range(1,5))+(("E05","GJ4"),("E05","E04"))


def export(name,rows,empty_fields=None):
    if not rows:
        require(empty_fields,"Unexpected empty output")
        with (DOC/(name+".csv")).open("w",newline="",encoding="utf8") as f:
            csv.writer(f).writerow(empty_fields)
        return
    fields = dict.fromkeys(k for r in rows for k in r)
    save(name,[fields|r for r in rows],DOC)


def check_controls(rows):
    refs = {(t["code"],t["scenario"],t["sample"]):t for code in CONTROL
            for name in ("fixed","delay") for t in read(name,baseline.DOC) if t["code"]==code
            and t["scenario"] in (*FIXED,"jitter","jitter_stress")}
    require(len(refs)==260,"Previous models missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete comparison")


VETOES = ("trend_veto","range_veto","turn_veto")


def audit_context(data):
    """Rebuild the three eligibility tests from bars closed before the proposal."""
    m,all_data = data
    _,plans,context = all_data["U04"]
    eps = model.EPS
    def eff(series):
        size = sum(abs(x) for x in series)
        return sum(series)/size if size>eps else 0.
    for i,p in plans.items():
        minute = int(m["time"][i])
        if not TICK_START<=minute<FINAL:
            continue
        ctx,s = context[minute],p.side
        require(i>=61 and minute-m["time"][i-61]==61*60,"M1 history gap")
        close = m["close"][i-61:i]
        moves = [b-a for a,b in zip(close,close[1:])]
        lo = min(m["low"][i-31:i-1])
        hi = max(m["high"][i-31:i-1])
        mid = round((lo+hi)/2,6)
        turns = sum(a*b<0 for a,b in zip(moves[-30:],moves[-29:]))
        fast,earlier = eff(moves[-10:]),eff(moves[-30:-10])
        require(abs(ctx.hour-eff(moves))<EPS and abs(ctx.efficiency-eff(moves[-30:]))<EPS
                and ctx.turns==turns and abs(ctx.fast-fast)<EPS and abs(ctx.earlier-earlier)<EPS
                and ctx.last_close==close[-1] and ctx.floor30==lo and ctx.roof30==hi
                and ctx.prior_high==m["high"][i-2] and ctx.prior_low==m["low"][i-2]
                and abs(ctx.body-close[-1]+m["open"][i-1])<EPS,"Market context mismatch")
        opposition = s*eff(moves)<=-.20+eps and ctx.m15==ctx.m30==-s
        inside = mid<close[-1]<=hi if s>0 else lo<=close[-1]<mid
        sideways = abs(eff(moves[-30:]))<=.20+eps and turns>=10 and inside
        twist = fast*earlier<0 and min(abs(fast),abs(earlier))+eps>=.20
        through = close[-1]>ctx.prior_high if s>0 else close[-1]<ctx.prior_low
        reversal = twist and not (fast*s>0 and s*ctx.body>0 and through)
        flags = (opposition,sideways,reversal)
        expected = tuple(reason for reason,active in zip(VETOES,flags) if active)
        require(tuple(model.tags(ctx,s))==expected,"Bar reconstruction mismatch")
        for code in TESTS:
            index = int(code[1:3])-1
            why = (VETOES[index] if flags[index] else None) if index<3 else next(iter(expected),None)
            require(model.veto(code.split("-")[0],ctx,s)==why,"Veto order mismatch")


def audit_signal(b,t,code):
    if code in TESTS:
        require(not model.veto(code.split("-")[0],b.info[t["opened"]],t["side"]),
                "Blocked entry filled")


def rejection(t,trace):
    require(trace and trace["side"]==t["side"],"Missing counterpart decision")
    if trace["gate"] not in VETOES:
        return None
    return trace["gate"]


def compare(rows,books,pairs,changes,blocked):
    """Price exit changes on original lots, then apply lot changes at the new net per lot."""
    for new,old_name in PAIRS:
        code,parent = new+"-P35",old_name+"-P35"
        r,ref = rows[code],rows[parent]
        tag = dict(scenario=r["scenario"],sample=r["sample"],code=code,parent=parent)
        def identify(t):
            return (t["opened"],t["side"],t["entry_ms"],t["entry"],t["original_sl"],t["tp"])
        account = {identify(t):t for t in books[code].ledger}
        prior = {identify(t):t for t in books[parent].ledger}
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
        # Only a real baseline fill paired to a candidate veto at that minute
        # has an observable foregone outcome. Other gate counts are not P&L.
        skipped = []
        if parent in CONTROL:
            trace = {x["minute"]:x for x in books[code].trace}
            for key in sorted(prior.keys()-shared):
                t = prior[key]
                opened = stamp(t["opened"])
                why = rejection(t,trace.get(opened))
                if not why:
                    continue
                require(opened not in {stamp(x["opened"]) for x in account.values()},"Skipped trade also filled")
                skipped.append(t["usd"])
                blocked.append(dict(**tag,opened=opened,closed=stamp(t["closed"]),side=t["side"],
                               gate=why,parent_usd=round(t["usd"],8),parent_reason=t["reason"]))
        delta = round(r["net"]-ref["net"],6)
        dd = round(r["dd_pct"]-ref["dd_pct"],6)
        require(abs(exit_delta+size_delta+unmatched-delta)<1e-5,"P&L decomposition mismatch")
        pairs.append(dict(**tag,net=r["net"],parent_net=ref["net"],delta=delta,
                          dd_pct=r["dd_pct"],parent_dd=ref["dd_pct"],dd_delta=dd,
                          ahead=delta>0,lower_dd=dd<0,joint=delta>0 and dd<0,
                          blocked=len(skipped),avoided_losses=sum(x<0 for x in skipped),
                          missed_wins=sum(x>0 for x in skipped),direct_delta=round(-sum(skipped),8),
                          indirect_delta=round(delta+sum(skipped),8),
                          shared=len(shared),changed_exits=changed,exit_delta=round(exit_delta,8),
                          size_delta=round(size_delta,8),unmatched_delta=round(unmatched,8)))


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
            parent = "GJ4-P35" if code in ("GJ4-P35","E05-P35") else "G15D4-P35"
            t = trades[req["minute"]]
            labels[req["minute"]] = baseline.audit_fill(b,t,req,clock,parent)
            audit_signal(b,t,code)
    audit_stop(b,clock,trades)
    over4 = []
    metrics = q.measure(b,opts,tag,over4)
    before = len(events)
    risk.append(old.risk_audit(b,tag,events,metrics))
    require(len(over4)==sum(max(t[k] for k in q.METRICS)>4+EPS for t in events[before:]),
            "Overrun count mismatch")
    gates = Counter(event["gate"] for event in b.trace)
    require({(stamp(t),reason) for t,reason in b.rejected.items()}==
            {(x["minute"],x["gate"]) for x in b.trace if x["gate"] in VETOES},
            "Rejected quote decision mismatch")
    r.update(quote_trend_veto=gates["trend_veto"],quote_range_veto=gates["range_veto"],
             quote_turn_veto=gates["turn_veto"])
    require(sum(event["decision"]=="opened" for event in b.trace)==len(trades),"Missing entry trace")
    r.update(skipped_atr=b.skips["atr_cost"],skipped_market=b.skips["condition"],
             skipped_side=b.skips["confirmation"],discounted=sum(t["factor"]<1 for t in b.ledger),
             **breakdown(b.ledger))
    return {**tag,**r,**metrics,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],"quote_gate_ratio":gates["condition"],
            "eligible_trades":sum(b.wants_trail(t["opened"]) for t in b.ledger),
            "trail_updates":b.trail_updates,"gross_limit":b.limit,
            "cost":opts["cost"],"slip":b.slip,"fee":b.fee},b,labels


def summarize(rows,codes):
    refs = {(r["scenario"],r["sample"]):r for r in rows if r["code"]=="G15D4-P35"}
    table = []
    for mode in (*FIXED,"jitter","jitter_stress"):
        for code in codes:
            g = [t for t in rows if t["scenario"]==mode and t["code"]==code]
            base = [refs[mode,t["sample"]] for t in g]
            net = [r["net"] for r in g]
            dd = [r["dd_pct"] for r in g]
            delta = [t["net"]-r["net"] for t,r in zip(g,base,strict=True)]
            lower = [t["dd_pct"]<r["dd_pct"] for t,r in zip(g,base,strict=True)]
            table.append(dict(scenario=mode,code=code,runs=len(g),positive=sum(x>0 for x in net),
                flat=net.count(0),median=round(median(net),6),worst=min(net),best=max(net),
                median_dd_pct=round(median(dd),6),worst_dd_pct=max(dd),
                median_trades=median(r["trades"] for r in g),no_trades=sum(not r["trades"] for r in g),
                max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                ahead_g15d4=sum(x>0 for x in delta),lower_dd_g15d4=sum(lower),
                joint_g15d4=sum(x>0 and y for x,y in zip(delta,lower,strict=True)),
                median_delta_g15d4=round(median(delta),6)))
    return table


def main():
    start = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Trading SDK unexpectedly imported")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==7 and set(codes)==set((*CONTROL,*TESTS)),"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    audit_context(data)
    fixed,delay,trades,decisions,risk,events = [],[],[],[],[],[]

    changes,pairs,blocked = [],[],[]

    def replay(mode,sample,opts):
        outcomes,books = {},{}
        for code in codes:
            r,b,assigned = trial(data,clock,code,mode,sample,opts,risk,events)
            outcomes[code],books[code] = r,b
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
                trades.extend(dict(t,scenario=mode,code=code,quote_label=assigned[stamp(t["opened"])],
                                   opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                decisions.extend(dict(scenario=mode,code=code,**event) for event in b.trace)
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

        compare(outcomes,books,pairs,changes,blocked)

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
    export("blocked",blocked,("scenario","sample","code","parent","opened","closed","side","gate","parent_usd","parent_reason"))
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
    print("Matched 260 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
