"""Replay the capped T01A profiles on recorded MT5 quotes at matched delays."""
from collections import Counter
from statistics import median
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))

import m1_robust_quotes as prior
from m1_t01a import CODES, DOC as OUT, prepare, run, unpack
from m1_stability import DOC as OLD
from m1_exposure4_quotes import DOC as UNCAPPED
from m1_lab import DAY, TICK_START, FINAL, engine, read, require, stamp
from m1_limits_rules import volume
from m1_scenarios_quotes import build, source, save

DOC = OUT/"quotes"
EPS = 1e-7
METRICS = ("ticket_fill","open_fill","ticket_loss","session_loss")


def measure(book,opts,tag,events):
    """Rebuild submitted size without knowing fill quotes. Audit the realized path."""
    profile = unpack(tag["code"])[1]
    fills = {}
    for q in book.requests:
        delay = opts.get("schedule")
        pre,wire = delay.by_label[q["minute"]] if delay else (opts["pre"],opts["wire"])
        check = opts["extra"] if q["refresh"] else pre
        require(q["send_ms"]==q["decision_ms"]+check and q["arrival_ms"]==q["send_ms"]+wire,
                "Timing mismatch")
        unit = abs(q["quote"]+q["side"]*book.slip-q["stop"])+book.slip+book.fee
        require(abs(q["lots"]-volume(q["basis"]*q["tier"]/100,unit))<EPS
                and abs(q["planned_pct"]-100*q["lots"]*unit/q["basis"])<EPS
                and 0<q["planned_pct"]<=q["tier"]+EPS and q["tier"]<=profile.ticket+EPS
                and q["book_pct"]<=profile.book+EPS and q["projected"]>=-profile.daily-EPS,
                "Decision budget or lot sizing mismatch")
        if q["status"]=="filled":
            require(q["minute"] not in fills,"Duplicate fill")
            fills[q["minute"]] = q
    peak = {k:0. for k in METRICS}
    over = Counter()
    pnl = Counter()
    for t in book.ledger:
        q = fills.pop(stamp(t["opened"]))
        day = t["opened"]//DAY
        require(day not in opts.get("omit",()) and t["side"]==q["side"]
                and t["lots"]==q["lots"] and t["basis"]==q["basis"] and t["tp"]==q["target"]
                and t["original_sl"]==q["stop"] and t["entry_ms"]==q["arrival_ms"]
                and abs(t["entry"]-q["fill_quote"]-q["side"]*book.slip)<EPS
                and abs(t["planned"]*100/q["basis"]-q["planned_pct"])<EPS,
                "Bracket, lots or basis changed in transit")
        filled = (abs(q["fill"]-q["stop"])+book.slip+book.fee)*q["lots"]*100/q["basis"]
        require(abs(filled-q["fill_stop_pct"])<EPS
                and abs(100*t["usd"]/t["basis"]-t["realized_pct"])<EPS,"Risk mismatch")
        pnl[day] += t["usd"]
        values = dict(ticket_fill=filled,open_fill=t["actual_open_pct"],
                      ticket_loss=-t["realized_pct"],session_loss=-100*pnl[day]/t["day_open"])
        for key,v in values.items():
            peak[key] = max(peak[key],v)
            over[key] += v>4+EPS
        if max(values.values())>4+EPS:
            events.append(dict(**tag,opened=q["minute"],closed=stamp(t["closed"]),side=t["side"],
                               reason=t["reason"],lots=t["lots"],planned_pct=q["planned_pct"],
                               planned_book=q["book_pct"],transit_move=q["transit_move"],
                               entry=t["entry"],original_sl=t["original_sl"],exit=t["exit"],
                               usd=t["usd"],**values))
    require(not fills,"Unmatched order")
    return {**{"max_"+k:round(peak[k],8) for k in METRICS},
            **{"over4_"+k:over[k] for k in METRICS}}


def simulate(ctx,code,scenario,sample,events,**opts):
    m,data,clock = ctx
    r,b = run(m,data,code,TICK_START,FINAL,clock=clock,**opts)
    require(r["sessions"]==15 and r["code"]==code and r["trades"]==r["buys"]+r["sells"]
            and all(t["gross_at_order"]<=6+EPS for t in b.ledger)
            and abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5,"Account mismatch")
    tag = dict(code=code,scenario=scenario,sample=sample)
    r["cap_reductions"] = sum(t["tier"]<t["original_tier"]-EPS for t in b.ledger)
    r["median_risk"] = round(median(100*t["planned"]/t["basis"] for t in b.ledger),8) if b.ledger else 0.
    return {**tag,**r,**measure(b,opts,tag,events)},b


def verify(rows,name,count):
    """Reconcile every P20 account with the archived stability study."""
    key = "phase" if name=="fixed" else "test"
    old = {(r[key],r.get("sample","")):r for r in read("quotes" if name=="fixed" else "timing",OLD)
           if r["code"]=="T01A" and (name=="fixed" or (name=="omissions")==(r[key]=="omit"))}
    require(len(rows)==len(CODES)*count and len(old)==count,"Missing controls")
    refs = {(t['profile'],t['scenario'],t['sample']):t for t in read(name,UNCAPPED) if t['model']=="B02"}
    for r in rows:
        s,i = r["scenario"],str(r["sample"])
        if r["profile"]=="P20":
            ref = old.pop((s,i))
            require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                        ("buys","sells","trades","net","dd_pct","pullbacks","cost_usd","peak_risk","peak_gross")),
                    f"Control failed for {s} {i}")
        prev = refs[r["profile"],s,i]
        r["b02_net"] = float(prev["net"])
        r["b02_dd_pct"] = float(prev["dd_pct"])
    require(not old,"Incomplete P20 parity")


def summarize(rows):
    index = {(r["code"],r["scenario"],r["sample"]):r for r in rows}
    require(len(index)==len(rows),"Duplicate result")
    out = []
    for scenario in ("jitter","extra","omit"):
        for code in CODES:
            records = [r for r in rows if r["code"]==code and r["scenario"]==scenario]
            require(len(records)==(15 if scenario=="omit" else prior.COUNT),"Missing schedules")
            pairs = [(r,index["T01A-P20",scenario,r["sample"]]) for r in records]
            net = [r["net"] for r in records]
            delta = [round(x["net"]-y["net"],6) for x,y in pairs]
            out.append(dict(code=code,scenario=scenario,runs=len(net),
                positive=sum(x>0 for x in net),negative=sum(x<0 for x in net),flat=net.count(0),
                worst=min(net),median=round(median(net),6),best=max(net),
                worst_dd_pct=max(r["dd_pct"] for r in records),
                peak_gross=max(r["peak_gross"] for r in records),peak_risk=max(r["peak_risk"] for r in records),
                ahead_b02=sum(x["net"]>x["b02_net"] for x in records),
                joint_b02=sum(x["net"]>x["b02_net"] and x["dd_pct"]<x["b02_dd_pct"] for x in records),
                median_dd_pct=median(r["dd_pct"] for r in records),
                median_trades=median(r["trades"] for r in records),
                ahead_p20=sum(x>0 for x in delta),tied_p20=delta.count(0),
                behind_p20=sum(x<0 for x in delta),median_delta_p20=round(median(delta),6),
                lower_dd_p20=sum(x["dd_pct"]<y["dd_pct"] for x,y in pairs),
                joint_p20=sum(x["net"]>y["net"] and x["dd_pct"]<y["dd_pct"] for x,y in pairs),
                **{"max_"+k:max(r["max_"+k] for r in records) for k in METRICS},
                **{"runs_over4_"+k:sum(r["over4_"+k]>0 for r in records) for k in METRICS}))
    return out


def main():
    m,quotes,days = source()
    candles,clock = build(m,quotes,days,range(len(days)),days,TICK_START)
    ctx = (*prepare(engine(candles,FINAL)),clock)
    fixed,orders,trades,events = [],[],[],[]
    for code in CODES:
        for name in prior.SETTINGS:
            opts = prior.settings(name)
            r,b = simulate(ctx,code,name,"",events,**opts)
            fixed.append({**r,**opts})
            if name=="main":
                print(code,r["net"],r["dd_pct"],flush=True)
                orders.extend(dict(q,code=code) for q in b.requests)
                trades.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]))
                              for t in b.ledger)
    verify(fixed,"fixed",len(prior.SETTINGS))
    for name,rows in (("fixed",fixed),("requests",orders),("trades",trades)):
        fields = dict.fromkeys(k for r in rows for k in r)
        save(name,[fields|r for r in rows],DOC)
    omit,delay = [],[]
    for d in days:
        for code in CODES:
            r,_ = simulate(ctx,code,"omit",stamp(d)[:10],events,**prior.settings("main"),omit=(d//DAY,))
            omit.append(r)
    verify(omit,"omissions",len(days))
    save("omissions",omit,DOC)
    labels = {int(t):stamp(t) for t in ctx[0]["time"]}
    for draw,pairs in prior.schedules(ctx[0]["time"]):
        schedule = prior.Schedule(pairs,labels)
        for scenario,extra in (("jitter",0),("extra",150)):
            for code in CODES:
                r,_ = simulate(ctx,code,scenario,draw,events,pre=150,wire=250,extra=extra,
                               cost=1,schedule=schedule)
                delay.append(r)
        if draw%8==0:
            print("Paired schedules",draw,flush=True)
    verify(delay,"delay",2*prior.COUNT)
    save("delay",delay,DOC)
    save("summary",summarize(delay+omit),DOC)
    if events:
        save("overruns",events,DOC)
    print("Verified",len(fixed)+len(delay)+len(omit),"runs and",len(events),"overrun records")


if __name__=="__main__":
    main()
