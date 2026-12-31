"""Offline paired exposure audit for selected sizing models on recorded MT5 bid/ask."""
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

import m1_qexposure as model
import m1_qualitysize_quotes as prior_audit
import m1_entryguard as entry
import m1_entryguard_quotes as baseline
import m1_j18size_quotes as old
from m1_j18guard_quotes import audit_stop
from m1_lab import FINAL, TICK_START, engine, read, require, stamp
from m1_robust_quotes import Schedule, schedules, settings
from m1_scenarios_quotes import build, source, save
from m1_u04blend import branch, breakdown, unpack

DOC = model.DOC/"quotes"
EPS = q.EPS
FIXED = ("main","stress")
PARENTS = ("G15D4Q","E03Q","E02")
MAXIMA = {"original":4.,"X48":4.8,"X60":6.,"X80":8.,"C48":4.8}
CONTROL = tuple(x+"-P35" for x in PARENTS)
TESTS = tuple(x+variant+"-P35" for x in PARENTS for variant in MAXIMA if variant!="original")
PAIRS = (tuple((x+variant,x) for x in PARENTS for variant in MAXIMA if variant!="original")
         +tuple((x+"C48",x+other) for x in PARENTS for other in ("X48","X80")))
J18 = unpack("J18-P35")[0]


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
            for name in ("fixed","delay") for t in read(name,prior_audit.DOC) if t["code"]==code
            and t["scenario"] in (*FIXED,"jitter","jitter_stress")}
    require(len(refs)==390,"Previous models missing")
    fields = ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","max_ticket_loss",
              "max_open_fill","peak_gross","trail_updates","tightened","median_lot","peak_book")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop((t["code"],t["scenario"],str(t["sample"])))
            require(all(abs(float(r[k])-t[k])<1e-5 for k in fields),"Control changed")
    require(not refs,"Incomplete comparison")


VETOES = ("trend_veto","range_veto","turn_veto")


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
                          same_trades=len(account)==len(shared)==len(prior) and changed==0,
                          shared=len(shared),changed_exits=changed,exit_delta=round(exit_delta,8),
                          size_delta=round(size_delta,8),unmatched_delta=round(unmatched,8)))


def family(name):
    parent, = (x for x in PARENTS if name.startswith(x))
    return parent,name[len(parent):] or "original"


def bound(name,factor):
    _,exposure = family(name)
    return min(8*factor,4.8) if exposure=="C48" else factor*MAXIMA[exposure]


def max_tier(name,streak,strong,ctx,spread,factor,basis,unit,ask,used):
    base = 1.75*(.5 if streak>=2 else .75 if streak else 2. if strong else 1.)
    tier = base*factor
    if ctx.kind=="pullback" and ctx.atr+model.EPS<8*spread:
        tier *= .5
    free = max(0.,bound(name,factor)*basis/ask-used)
    return base,min(tier,100*free*unit/basis)


class Auditor(model.Book):
    """Observe all sizing attempts, including submitted orders that did not fill."""
    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        actual = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis>0:
            ctx = self.info[minute]
            unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
            factor = prior_audit.calculate(family(self.model)[0],ctx,side,spread+2*self.slip+self.fee,
                               basis,self.closed_peak)[-1]
            _,expected = max_tier(self.model,self.streak,minute in self.strong,ctx,spread,factor,
                                  basis,unit,ask,sum(p.lots for p in positions))
            require(abs(actual-expected)<EPS,"Sizing at submission")
        return actual


def audit_fill(b,t,req,clock,code):
    side,name = t["side"],code.split("-")[0]
    minute,ms = req["minute"],req["decision_ms"]
    price = q.replay_price(clock,minute,side,ms)
    other = q.replay_price(clock,minute,-side,ms)
    ask,spread = max(price,other),abs(price-other)
    require(req["quote"]==price and req["fill_quote"]==q.replay_price(clock,minute,side,req["arrival_ms"]),
            "Submitted or filled price differs from recorded quotes")
    basis,cost = t["basis"],spread+2*b.slip+b.fee
    ctx = b.info[t["opened"]]
    parent,exposure = family(name)
    base_entry,mode,base,score,adverse,restored,factor = prior_audit.calculate(
        parent,ctx,side,cost,basis,t["order_peak"])
    cap = bound(name,factor)
    require(b.model==name and b.variant==base_entry and t["parent"]==model.parent(name)==parent and
            b.limit==MAXIMA[exposure] and t["exposure_mode"]==model.mode(name)==exposure and
            not entry.veto(base_entry,ctx,side) and ctx.atr+model.EPS>=2*cost and
            ctx.ratio+model.EPS<2.,"Entry or guard mismatch")
    require(t["sizing_mode"]==mode and t["quality"]==score and t["adverse"]==adverse and
            t["original_factor"]==base and t["restored"]==restored and t["factor"]==factor and
            t["ceiling"]==cap and t["gross_at_order"]<=cap+EPS,"Quality factor or cap")
    label = branch(J18,ctx,side,cost)
    require(t["branch"]==label and t["trail_eligible"] and b.wants_trail(t["opened"]),"Stop policy")
    used = round(t["gross_at_order"]*basis/ask-t["lots"],2)
    require(used>=0 and abs((used+t["lots"])*ask/basis-t["gross_at_order"])<EPS,"Open volume")
    unit = abs(price+side*b.slip-req["stop"])+b.slip+b.fee
    raw,tier = max_tier(name,req["streak"],req["strong"],ctx,spread,factor,basis,unit,ask,used)
    require(abs(req["tier"]-tier)<EPS and abs(raw-t["original_tier"])<EPS and
            abs(tier-t["tier"])<EPS and abs(q.volume(basis*tier/100,unit)-t["lots"])<EPS,
            "Submitted lots or ticket risk")
    return label


def trial(data,clock,code,mode,sample,opts,risk,events):
    tag = dict(study="historical",scenario=mode,sample=sample,code=code)
    r,b = model.run(*data,code,TICK_START,FINAL,book_type=Auditor,clock=clock,**opts)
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
            t = trades[req["minute"]]
            labels[req["minute"]] = audit_fill(b,t,req,clock,code)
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
    require(r["above_four"]==sum(t["gross_at_order"]>4+model.EPS for t in b.ledger)
            and r["over_original"]==sum(t["gross_at_order"]>4*t["factor"]+model.EPS for t in b.ledger)
            and r["clipped"]==sum(t["exposure_mode"]=="C48" and 8*t["factor"]>4.8+model.EPS
                                   for t in b.ledger),"Exposure count")
    r.update(skipped_atr=b.skips["atr_cost"],skipped_market=b.skips["condition"],
             restored=sum(t["restored"] for t in b.ledger),
             skipped_side=b.skips["confirmation"],discounted=sum(t["factor"]<1 for t in b.ledger),
             **breakdown(b.ledger))
    return {**tag,**r,**metrics,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],"quote_gate_ratio":gates["condition"],
            "eligible_trades":sum(b.wants_trail(t["opened"]) for t in b.ledger),
            "trail_updates":b.trail_updates,"gross_limit":b.limit,
            "cost":opts["cost"],"slip":b.slip,"fee":b.fee},b,labels


def effects(pairs):
    rows = []
    for mode in (*FIXED,"jitter","jitter_stress"):
        for new,old_name in PAIRS:
            code,parent = new+"-P35",old_name+"-P35"
            g = [t for t in pairs if (t["code"],t["parent"],t["scenario"])==(code,parent,mode)]
            same = [t for t in g if t["same_trades"]]
            require(len(g)==(1 if mode in FIXED else 64),"Paired account missing")
            rows.append(dict(code=code,parent=parent,scenario=mode,runs=len(g),
                ahead=sum(t["ahead"] for t in g),lower_dd=sum(t["lower_dd"] for t in g),
                ties=sum(t["delta"]==0 for t in g),joint=sum(t["joint"] for t in g),
                median_delta=round(median(t["delta"] for t in g),6),
                median_dd_delta=round(median(t["dd_delta"] for t in g),6),
                same_trades=len(same),same_ahead=sum(t["ahead"] for t in same),
                same_median_delta=round(median(t["delta"] for t in same),6) if same else None))
    return rows


def summarize(rows,codes):
    refs = {(r["scenario"],r["sample"],r["code"]):r for r in rows if r["code"] in CONTROL}
    table = []
    for mode in (*FIXED,"jitter","jitter_stress"):
        for code in codes:
            g = [t for t in rows if t["scenario"]==mode and t["code"]==code]
            reference = family(code.split("-")[0])[0]+"-P35"
            base = [refs[mode,t["sample"],reference] for t in g]
            net = [r["net"] for r in g]
            dd = [r["dd_pct"] for r in g]
            delta = [t["net"]-r["net"] for t,r in zip(g,base,strict=True)]
            lower = [t["dd_pct"]<r["dd_pct"] for t,r in zip(g,base,strict=True)]
            table.append(dict(scenario=mode,code=code,parent=reference,runs=len(g),positive=sum(x>0 for x in net),
                flat=net.count(0),median=round(median(net),6),worst=min(net),best=max(net),
                median_dd_pct=round(median(dd),6),worst_dd_pct=max(dd),
                median_trades=median(r["trades"] for r in g),no_trades=sum(not r["trades"] for r in g),
                max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                ahead_parent=sum(x>0 for x in delta),lower_dd_parent=sum(lower),
                joint_parent=sum(x>0 and y for x,y in zip(delta,lower,strict=True)),
                median_delta_parent=round(median(delta),6)))
    return table


def both_costs(pairs):
    """Use one schedule identifier for the paired cost levels."""
    out = []
    for candidate,parent in PAIRS:
        code,base = candidate+"-P35",parent+"-P35"
        group = [t for t in pairs if (t["code"],t["parent"])==(code,base)]
        for first,second in (("main","stress"),("jitter","jitter_stress")):
            a,b = ({t["sample"]:t for t in group if t["scenario"]==mode} for mode in (first,second))
            require(set(a)==set(b) and len(a)==(1 if first=="main" else 64),"Unpaired costs")
            out.append(dict(code=code,parent=base,scenario=first,runs=len(a),
                ahead_both=sum(a[i]["ahead"] and b[i]["ahead"] for i in a),
                joint_both=sum(a[i]["joint"] and b[i]["joint"] for i in a),
                profitable_both=sum(a[i]["net"]>0 and b[i]["net"]>0 for i in a),
                identical_lists_both=sum(a[i]["same_trades"] and b[i]["same_trades"] for i in a)))
    return out


def main():
    start = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Trading SDK unexpectedly imported")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==15 and set(codes)==set((*CONTROL,*TESTS)),"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    baseline.audit_context(data)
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
    require(len(delay)==1920 and len(fixed)==30 and
            len({(r["scenario"],r["sample"],r["code"]) for r in rows})==len(risk)==1950,
            "Incomplete quote matrix")
    check_controls(rows)
    require(len(pairs)==130*len(PAIRS),"Incomplete pair set")
    export("matched",pairs)
    export("effects",effects(pairs))
    export("both-costs",both_costs(pairs))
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
    print("Matched 390 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
