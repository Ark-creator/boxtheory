"""Offline cost and timing replay. Preserve recorded quotes across all paired accounts."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)

import numpy as np
import m1_j18guard as model
from m1_u04blend import branch, gate, trailing, weight
from m1_lab import DAY, FINAL, TICK_START, engine, read, require, stamp
from m1_scenarios_quotes import SESSIONS, build, source, save
from m1_robust_quotes import SETTINGS, Schedule, schedules, settings

DOC = model.DOC/"quotes"
SEED = 2026122773
PATHS = 12
REFERENCE = ("J12D1-P35","G15D4-P35","J18-P35")
EPS = q.EPS


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    require(rows,"Empty quote export "+name)
    save(name,[fields|r for r in rows],DOC)


def draws(days):
    """Rotate within weekdays to balance source use without choosing paths by returns."""
    rng = np.random.default_rng(SEED)
    seen = {digest for _,_,_,_,digest in q.draws(days)}
    for src in (q.recent,q.adaptive,q.hybrid,q.swing):
        seen.update(q.fingerprint(days,picks) for _,_,picks in src(days))
    seen.update(digest for _,_,_,_,digest in q.shield(days))
    for src in (q.scenarios,q.climate):
        seen.update(q.fingerprint(days,picks) for _,picks in src(days))
    seen.update(q.fingerprint(days,picks) for _,_,picks,_,_ in q.stability(days))
    for batch in range(PATHS//3):
        for attempt in range(200):
            # The local capture starts on Friday. Draw two consecutive source
            # sessions at a time unless the next weekday crosses a Friday boundary.
            picks = []
            while len(picks)<len(SESSIONS):
                i = len(picks)
                starts = [k for k,t in enumerate(days) if (t-SESSIONS[i])%(7*DAY)==0]
                k = int(rng.choice(starts))
                n = min(2 if batch%2==0 else 4,len(SESSIONS)-i,5-k%5)
                while any((days[k+j]-SESSIONS[i+j])%(7*DAY) for j in range(n)):
                    n -= 1
                picks.extend(range(k,k+n))
            freq = Counter(picks)
            if len(freq)<15 or max(freq.values())>5:
                continue
            variants = [tuple((i+5*j)%15 for i in picks) for j in range(3)]
            hashes = [q.fingerprint(days,v) for v in variants]
            if not seen.intersection(hashes):
                seen.update(hashes)
                break
        else:
            raise RuntimeError("Unable to sample matched weekdays")
        for j,(picks,digest) in enumerate(zip(variants,hashes,strict=True)):
            require(all((days[i]-t)%(7*DAY)==0 for i,t in zip(picks,SESSIONS,strict=True)),
                    "Weekday mismatch")
            yield 1+3*batch+j,2 if batch%2==0 else 4,picks,digest


def audit_stop(book,clock,trades):
    stops = {k:t["original_sl"] for k,t in trades.items()}
    for item in book.moves:
        k,s = item["opened"],item["side"]
        t,new,mark = trades[k],item["new"],item["price"]
        unit = abs(t["entry"]-t["original_sl"])
        require(k<item["moved"]<=stamp(t["closed"]) and s==t["side"] and
                book.wants_trail(t["opened"]) and q.replay_price(clock,item["moved"],-s)==mark
                and stops[k]==item["old"] and s*(new-stops[k])>EPS
                and s*(new-t["entry"])+EPS>=book.slip+book.fee
                and s*(mark-t["entry"])+EPS>=book.policy_rule.trigger*unit
                and s*(mark-new)+EPS>=book.policy_rule.distance*item["atr"]
                and min(s*(mark-new),s*(t["tp"]-mark))>=.20-EPS,"Invalid trailed stop")
        stops[k] = new
    require(all(t["sl"]==stops[k] for k,t in trades.items()),"Missing stop update")


def guard_audit(b,t,ctx,s,cost,entry,other,req):
    """Independently reconstruct the frozen policy on each filled request."""
    rule = b.guard
    basis,peak = t["basis"],t["order_peak"]
    spread = abs(entry-other)
    opposed = sum((s*ctx.fast<=-.20+model.EPS,s*ctx.earlier<=-.20+model.EPS,
                   ctx.m5==-s))>=2
    require(not (rule.conflict=="skip" and opposed) and ctx.atr+model.EPS>=1.5*cost
            and not model.gate(rule,ctx,s,cost),"Vetoed order reached fill")
    small = ctx.atr+model.EPS<rule.minimum*cost
    brake = rule.brake and basis<=.96*peak+model.EPS
    factor = .5**sum((opposed,small,brake))
    require(factor==model.weight(rule,ctx,s,cost,basis,peak),"Reduction mismatch")
    # Use pre-fill prices, existing position volume and initial stop only.
    ask = max(entry,other)
    prior = round(t["gross_at_order"]*basis/ask-t["lots"],2)
    require(prior>=0 and abs(ask*(prior+t["lots"])/basis-t["gross_at_order"])<EPS,
            "Open position reconciliation")
    remaining = 4*factor*basis/ask-prior
    unit = abs(entry+s*b.slip-req["stop"])+b.slip+b.fee
    tier = t["original_tier"]*factor
    if ctx.kind=="pullback" and ctx.atr+model.EPS<8*spread:
        tier *= .5
    require(abs(t["tier"]-min(tier,100*remaining*unit/basis))<EPS,
            "Scaled ticket budget mismatch")
    return factor


def trial(data,clock,tag,a,z,opts):
    code = tag["code"]
    r,b = model.run(*data,code,a,z,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(a<=t["opened"]<=t["closed"]<z for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            abs(r["balance"]-1000-r["net"])<1e-5 and
            b.initial==1000 and b.leverage==500 and not b.active and b.limit==4.,
            "Account or gross limit mismatch")
    require(abs(b.slip-.10*opts["cost"])<EPS and abs(b.fee-.07*opts["cost"])<EPS,
            "Execution cost mismatch")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    for req in b.requests:
        if req["status"]!="filled":
            continue
        label,s = req["minute"],req["side"]
        entry = q.replay_price(clock,label,s,req["decision_ms"])
        other = q.replay_price(clock,label,-s,req["decision_ms"])
        require(entry==req["quote"] and q.replay_price(clock,label,s,req["arrival_ms"])==req["fill_quote"],
                "Submitted or filled quote mismatch")
        t = trades[label]
        cost = abs(entry-other)+2*b.slip+b.fee
        ctx = b.info[t["opened"]]
        if b.blend:
            route = branch(b.blend,ctx,s,cost)
            require(route==t["branch"] and t["trail_eligible"]==trailing(b.blend,route),
                    "Route or trailing eligibility mismatch")
        if code in REFERENCE:
            factor = weight(b.protection,ctx,s,cost,t["basis"],t["order_peak"])
            require(not gate(b.protection,ctx,s,cost),"Reference trade failed entry guard")
        else:
            factor = guard_audit(b,t,ctx,s,cost,entry,other,req)
        require(abs(t["factor"]-factor)<EPS and abs(t["ceiling"]-4*factor)<EPS
                and t["gross_at_order"]<=t["ceiling"]+EPS
                and t["tier"]<=t["original_tier"]*factor+EPS,
                "Decision-time sizing mismatch")
    audit_stop(b,clock,trades)
    errors = []
    metrics = q.measure(b,opts,tag,errors)
    require(not errors,"Exposure exceeded 4%")
    gates = Counter(event["gate"] for event in b.trace)
    require(sum(event["decision"]=="opened" for event in b.trace)==len(trades),"Missing entry trace")
    if b.guard is not None:
        for event in b.trace:
            if event["gate"]!="confirmation":
                continue
            ctx = b.info[int(np.datetime64(event["minute"],"s").astype(np.int64))]
            require(b.guard.conflict=="skip" and model.opposition(ctx,event["side"])>=2,
                    "Conflicting signal veto mismatch")
    return {**tag,**r,**metrics,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
            "quote_gate_atr":gates["atr_cost"],"quote_gate_side":gates["confirmation"],
            "eligible_trades":sum(b.wants_trail(t["opened"]) for t in b.ledger),
            "trail_updates":b.trail_updates,"gross_limit":b.limit,
            "cost":opts["cost"],"slip":b.slip,"fee":b.fee},b


def summarize(rows,codes):
    refs = {(r["scenario"],r["sample"]):r for r in rows if r["code"]=="J18-P35"}
    table = []
    for mode in dict.fromkeys(r["scenario"] for r in rows):
        for code in codes:
            g = [r for r in rows if r["scenario"]==mode and r["code"]==code]
            base = [refs[mode,r["sample"]] for r in g]
            net = [r["net"] for r in g]
            dd = [r["dd_pct"] for r in g]
            better = [r["net"]>b["net"] for r,b in zip(g,base)]
            safer = [r["dd_pct"]<b["dd_pct"] for r,b in zip(g,base)]
            out = dict(scenario=mode,code=code,runs=len(g),positive=sum(x>0 for x in net),
                       flat=net.count(0),median=round(median(net),6),worst=min(net),best=max(net),
                       median_dd_pct=round(median(dd),6),worst_dd_pct=max(dd),
                       median_trades=median(r["trades"] for r in g),
                       no_trades=sum(not r["trades"] for r in g),
                       max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                       ahead_j18=sum(better),lower_dd_j18=sum(safer),
                       joint_j18=sum(x and y for x,y in zip(better,safer)),
                       median_delta_j18=round(median(r["net"]-b["net"] for r,b in zip(g,base)),6))
            if "first_net" in g[0]:
                out.update(paths=len(g),first_positive=sum(r["first_net"]>0 for r in g),
                           second_positive=sum(r["second_net"]>0 for r in g),
                           both_positive=sum(r["both_positive"] for r in g),
                           touched_4x=sum(r["peak_closed"]>=4000 for r in g))
            table.append(out)
    return table


def compare(rows):
    refs = {(r["code"],r["scenario"],r["sample"]):r for r in read("exits-quotes",q.OUT)
            if r["code"] in REFERENCE}
    require(len(refs)==195,"Missing archived controls")
    for r in rows:
        if r["code"] not in REFERENCE or r["scenario"] not in ("main","jitter"):
            continue
        ref = refs.pop((r["code"],r["scenario"],str(r["sample"])))
        require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                    ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk",
                     "max_ticket_loss","max_open_fill","peak_gross","trail_updates","tightened")),
                "Archived control mismatch")
    require(not refs,"Incomplete control comparison")


def historical(raw,codes):
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    data = model.prepare(engine(bars,FINAL))
    fixed,delay,trades,decisions = [],[],[],[]

    def replay(mode,sample,opts):
        for code in codes:
            tag = dict(study="historical",scenario=mode,sample=sample,code=code)
            r,b = trial(data,clock,tag,TICK_START,FINAL,opts)
            require(r["sessions"]==15,"Original coverage")
            if sample:
                delay.append(r)
            else:
                fixed.append({**r,**opts})
            if mode in ("main","stress"):
                trades.extend(dict(t,scenario=mode,code=code,opened=stamp(t["opened"]),
                                   closed=stamp(t["closed"])) for t in b.ledger)
                for event in b.trace:
                    minute = int(np.datetime64(event["minute"],"s").astype(np.int64))
                    ctx = b.info[minute]
                    decisions.append(dict(scenario=mode,code=code,**event,atr=ctx.atr,
                                          fast=ctx.fast,earlier=ctx.earlier,m5=ctx.m5,
                                          opposition=model.opposition(ctx,event["side"])))
                print(mode,code,r["trades"],r["net"],r["dd_pct"],flush=True)

    for mode in SETTINGS:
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
    compare(fixed+delay)
    require(len(delay)==512 and len(fixed)==24,"Original timing matrix")
    export("delay",delay)
    table = summarize(fixed+delay,codes)
    export("historical-summary",table)
    print("Matched all 195 archived controls",flush=True)
    for r in table:
        if r["scenario"].startswith("jitter"):
            print(r["code"],r["scenario"],r["positive"],r["median"],r["worst_dd_pct"],flush=True)


def synthetic(raw,codes):
    rows,calendar = [],[]
    for path,block,picks,digest in draws(raw[2]):
        bars,clock = build(*raw,picks,SESSIONS,FINAL)
        data = model.prepare(engine(bars,q.END))
        prefix = model.prepare(engine(bars,q.CUT)) if path==1 else None
        for mode in ("main","stress"):
            opts = settings(mode)
            for code in codes:
                tag = dict(study="resampled",scenario=mode,sample=path,code=code)
                r,b = trial(data,clock,tag,q.START,q.END,opts)
                first = [t for t in b.ledger if t["closed"]<q.CUT]
                if prefix:
                    _,early = model.run(*prefix,code,q.START,q.CUT,clock=clock,**opts)
                    require(early.ledger==first,"Later quotes changed first half")
                x = round(sum(t["usd"] for t in first),6)
                y = round(sum(t["usd"] for t in b.ledger if t["closed"]>=q.CUT),6)
                require(r["sessions"]==42 and abs(x+y-r["net"])<1e-5,"Month split")
                rows.append(dict(**r,path=path,block=block,sha256=digest,first_net=x,second_net=y,
                                 both_positive=x>0 and y>0))
        calendar.extend(dict(path=path,block=block,session=i+1,date=stamp(dest)[:10],
                            source_date=stamp(raw[2][source])[:10],sha256=digest)
                        for i,(source,dest) in enumerate(zip(picks,SESSIONS)))
        if path%3==0:
            print("Completed",path,"balanced paths",flush=True)
    counts = Counter(r["source_date"] for r in calendar)
    require(len({r["sha256"] for r in calendar})==PATHS and len(rows)==PATHS*8 and len(counts)==15,
            "Incomplete paired paths")
    for day in raw[2]:
        group = {counts[stamp(t)[:10]] for t in raw[2] if (t-day)%(7*DAY)==0}
        require(len(group)==1,"Unbalanced weekday dates")
    export("schedule",calendar)
    export("paths",rows)
    export("summary",summarize(rows,codes))


def main():
    begin = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Unexpected trading SDK")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==4 and set(REFERENCE)<set(codes),"Missing model")
    raw = source()
    historical(raw,codes)
    synthetic(raw,codes)
    print("Finished in",round(time.perf_counter()-begin,2),"seconds",flush=True)


if __name__=="__main__":
    main()
