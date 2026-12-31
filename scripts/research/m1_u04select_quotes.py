"""Offline U04 selections on the saved 15-session MT5 quotation archive."""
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

import m1_u04select as model
from m1_levelentry_hours import DOC as PRIOR
from m1_qualitysize_quotes import calculate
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
LIMITS = {"E03Q":4.,"UE48":4.8}
PARENTS = {prefix+name:parent for prefix,parent in (("E","E03Q"),("U","UE48"))
           for name in ("Only","Fixed","Switch","Cap")}
CONTROL = ("E03Q-P35","UE48-P35")
ROUTES = ("attack","defend","reduce")


def export(name,rows):
    if not rows:
        require(name=="overruns","Empty output")
        with (DOC/"overruns.csv").open("w",newline="",encoding="utf8") as f:
            csv.writer(f).writerow(("study","scenario","sample","code","opened","closed","side","reason",
                                    "lots","planned_pct","planned_book","transit_move","entry","original_sl",
                                    "exit","usd","ticket_fill","ticket_loss","open_fill","session_loss"))
        return
    keys = dict.fromkeys(k for r in rows for k in r)
    save(name,[keys|r for r in rows],DOC)


def check_controls(rows):
    """Reproduce the 260 exclude-midday accounts from the broker-hour study."""
    key = lambda t:(t["code"],t["scenario"],str(t["sample"]))
    refs = {key(t):t for t in read("quotes",PRIOR) if t["skip"]=="12-15"}
    require(len(refs)==260,"Previous control accounts missing")
    for t in rows:
        if t["code"] in CONTROL:
            r = refs.pop(key(t))
            for k in ("model","trades","buys","sells","active_sessions","sessions","net","dd_pct",
                      "peak_gross","max_ticket_loss","max_session_loss","best_day","best_day_net"):
                require(str(t[k])==r[k],f"Control mismatch {key(t)} {k}")
    require(not refs,"Incomplete control comparison")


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
        volume = sum((left[k]["lots"]-right[k]["lots"])*.5*(left[k]["usd"]/left[k]["lots"]+
                     right[k]["usd"]/right[k]["lots"]) for k in shared)
        exits = sum((left[k]["lots"]+right[k]["lots"])*.5*(left[k]["usd"]/left[k]["lots"]-
                    right[k]["usd"]/right[k]["lots"]) for k in shared)
        require(abs(delta-volume-exits)<1e-6,"Sizing and exit reconciliation")
        net = sum(t["usd"] for t in a.ledger)
        ref_net = sum(t["usd"] for t in b.ledger)
        require(abs(net-ref_net-(avoided-forgone+new_net+delta))<1e-6,"Missing trade effects")
        matched.append(dict(**tag,trades=len(left),parent_trades=len(right),kept=len(shared),
                     skipped=len(missed),missed_winners=sum(t["usd"]>0 for t in missed),
                     missed_losers=sum(t["usd"]<0 for t in missed),new=len(extra),
                     loss_avoided=round(avoided,6),profit_missed=round(forgone,6),new_net=round(new_net,6),
                     size_delta=round(volume,8),exit_delta=round(exits,8),
                     kept_delta=round(delta,6),net=round(net,6),parent_net=round(ref_net,6),
                     delta=round(net-ref_net,6)))
        if sample:
            continue
        parent_trace = {row["minute"]:row for row in b.trace}
        trace = {row["minute"]:row for row in a.trace}
        for k in sorted(left.keys()|right.keys()):
            x,y = left.get(k,{}),right.get(k,{})
            minute = stamp(k[0])
            details.append(dict(**tag,opened=minute,side=k[1],
                         status="kept" if x and y else "missed" if y else "new",
                         gate=trace.get(minute,{}).get("gate",""),lots=x.get("lots"),parent_lots=y.get("lots"),
                         route=x.get("route"),parent_route=y.get("route"),net=round(x.get("usd",0.),6),
                         parent_net=round(y.get("usd",0.),6),delta=round(x.get("usd",0.)-y.get("usd",0.),6),
                         selected=x.get("selected"),gross=x.get("gross_at_order"),parent_gross=y.get("gross_at_order"),
                         strong=(x or y)["strong"],parent_gate=parent_trace.get(minute,{}).get("gate","")))


def policy(name,ctx,s,cost,basis,peak,selected):
    """Cross-check the switch from completed bars and state at submission."""
    eps = model.EPS
    hit = ctx.last_close>ctx.prior_high if s>0 else ctx.last_close<ctx.prior_low
    turning = ctx.fast*ctx.earlier<0 and min(abs(ctx.fast),abs(ctx.earlier))+eps>=.2
    allowed = not turning or (s*ctx.body>0 and s*ctx.fast>0 and hit)
    require(selected or (ctx.atr+eps>=2*cost and ctx.ratio+eps<2. and allowed),"Entry veto bypassed")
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
    if allowed and strong and dd<.02:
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
    strong = t["opened"] in b.strong
    require(t["strong"]==req["strong"]==strong,"Original strong flag")
    variant = b.test_name[1:] if b.test_name in PARENTS else "control"
    require(variant!="Only" or strong,"Ordinary proposal in selective-only run")
    dd = max(0.,1-basis/t["order_peak"])+model.EPS
    selected = variant=="Cap" or (strong and (variant=="Fixed" or (variant=="Switch" and dd<.02)))
    require(t["selected"]==selected,"Wrong overrides")
    route,factor,cap = policy(name,ctx,side,cost,basis,t["order_peak"],selected)
    if selected:
        route = "attack"
        if variant!="Fixed":
            factor,cap = 1.,LIMITS[name]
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
            abs(r["balance"]-1000-r["net"])<1e-5 and b.test_name==r["model"]==code.split("-")[0] and
            b.name==b.model==model.parent(b.test_name)==PARENTS.get(b.test_name,b.test_name) and
            b.initial==1000 and b.leverage==500 and not b.active and r["sessions"]==15,
            "Account or calendar mismatch")
    require(abs(b.slip-.10*opts["cost"])<EPS and abs(b.fee-.07*opts["cost"])<EPS,
            "Wrong fee or slippage")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    require(all(not 12<=t["opened"]%model.DAY//3600<15 for t in b.ledger),"Midday entry")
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
    selected = [t for t in b.ledger if t["selected"]]
    taken = dict(selected=len(selected),selected_net=round(sum(t["usd"] for t in selected),6),
                 selected_peak_gross=max((t["gross_at_order"] for t in selected),default=0.),
                 strong_trades=sum(t["strong"] for t in b.ledger),
                 strong_net=round(sum(t["usd"] for t in b.ledger if t["strong"]),6))
    row = {**tag,**r,**metrics,**routes,**taken,"model":b.test_name,"tightened":sum(t["sl"]!=t["original_sl"] for t in b.ledger),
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
            suffix = model.parent(row["model"]).lower()
            for key in ("ahead_","lower_dd_","joint_","median_delta_","ahead_both_"):
                row[key+"parent"] = row[key+suffix]
            row.update(parent=model.parent(row["model"]),active=len(g)-row["no_trades"],
                       positive_active=sum(r["net"]>0 and r["trades"]>0 for r in g),
                       selected_runs=sum(r["selected"]>0 for r in g),
                       positive_selected_runs=sum(r["selected_net"]>0 for r in g),
                       median_peak_gross=round(median(r["peak_gross"] for r in g),6),
                       median_selected=median(r["selected"] for r in g),
                       median_selected_net=round(median(r["selected_net"] for r in g),6))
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
    require(len(codes)==10 and set(codes)==set(CONTROL)|{k+"-P35" for k in PARENTS},"Unexpected treatment panel")
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = model.prepare(engine(bars,FINAL))
    audit_context(data)
    require(all(not 12<=int(data[0]["time"][i])%model.DAY//3600<15 for i in data[1]["U04"][1]),
            "Midday proposal")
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
    print("Matched 260 controls in",round(time.perf_counter()-start,2),"seconds",flush=True)


if __name__=="__main__":
    main()
