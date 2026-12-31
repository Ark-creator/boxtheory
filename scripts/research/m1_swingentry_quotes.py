"""Frozen H01, swing-only and swing entry comparison on the original quote archive and fresh paired resamples."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time


def offline(event,args):
    """The replay only consumes local archives and never needs the trading SDK."""
    if (event=="import" and args[0]=="MetaTrader5") or event=="socket.connect":
        raise RuntimeError("Offline quote replay encountered a remote access attempt")


if __name__=="__main__":
    sys.addaudithook(offline)

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_hybrid as original
import m1_hybrid_quotes as previous
import m1_swingentry as model
from m1_u04adaptive_quotes import EPS,draws as adaptive,measure,pairing
from m1_u04future_quotes import draws as recent
from m1_lab import DAY,FINAL,TICK_START,engine,read,require,stamp
from m1_robust_quotes import Schedule,SETTINGS,settings,schedules
from m1_scenarios_quotes import SESSIONS,build,source,save
from m1_climate_quotes import draws as climate
from m1_scenarios_quotes import draws as scenarios
from m1_stability_blocks import draws as stability

DOC = model.DOC/"quotes"
ARCHIVE = previous.DOC
CONTROLS = tuple(f"{model}-{tier}" for model in ("H01","H01D2") for tier in ("P20","P35","P40"))
SEED = 2026122731
COUNT = 48
START,CUT,END = SESSIONS[0],SESSIONS[21],SESSIONS[-1]+DAY


def draws(days):
    rng = np.random.default_rng(SEED)
    seen = {tuple(p) for source_draw in (scenarios,climate) for _,p in source_draw(days)}
    seen.update(tuple(p) for _,_,p,_,_ in stability(days))
    seen.update(tuple(p) for _,_,p in recent(days))
    seen.update(tuple(p) for _,_,p in adaptive(days))
    seen.update(tuple(p) for _,_,p in previous.draws(days))
    for path in range(1,COUNT+1):
        block = 1 if path%2 else 3
        picks = []
        while len(picks)<len(SESSIONS):
            for size in range(min(block,len(SESSIONS)-len(picks)),0,-1):
                starts = [s for s in range(len(days)-size+1)
                          if all((days[s+k]-SESSIONS[len(picks)+k])%(7*DAY)==0 for k in range(size))]
                if starts:
                    s = int(rng.choice(starts))
                    picks.extend(range(s,s+size))
                    break
            else:
                raise ValueError("Cannot match weekdays")
        require(tuple(picks) not in seen and all((days[i]-d)%(7*DAY)==0
                for d,i in zip(SESSIONS,picks,strict=True)),"Repeated or mismatched path")
        seen.add(tuple(picks))
        yield path,block,picks


def timing(path,minutes):
    """Delays drawn before replay from a separate stream per path."""
    rng = np.random.default_rng([SEED,1,path])
    times = list(map(int,minutes))
    pairs = dict(zip(times,zip(rng.integers(50,301,len(times)).tolist(),
                               rng.integers(100,501,len(times)).tolist())))
    return Schedule(pairs,{t:stamp(t) for t in times})


def trial(ctx,tag,start,end,events,opts):
    data,clock = ctx
    code = tag["code"]
    r,b = model.run(*data,code,start,end,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(start<=t["opened"]<=t["closed"]<end for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            b.initial==1000 and b.leverage==500 and not b.active,"Incomplete account")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    for request in b.requests:
        if request["status"]=="filled":
            label,s = request["minute"],request["side"]
            require(previous.replay_price(clock,label,s,request["decision_ms"])==request["quote"]
                    and previous.replay_price(clock,label,s,request["arrival_ms"])==request["fill_quote"],
                    "Request or arrival quote mismatch")
            t = trades[label]
            other = previous.replay_price(clock,label,-s,request["decision_ms"])
            cost = abs(request["quote"]-other)+2*b.slip+b.fee
            ctx = b.info[t["opened"]]
            expected = original.route(b.hybrid,ctx,s,cost)
            require(expected==t["branch"] and t["trail_eligible"]==(expected==b.hybrid.trailing),
                    "Branch changed after order decision")
            if b.entry_rule:
                require(model.gate(b.entry_rule,ctx,s,cost,abs(request["quote"]-request["stop"])) is None,
                        "Filled order failed its swing entry checks")
    if not code.startswith("H01-"):
        require(not b.moves and all(not t["trail_eligible"] for t in b.ledger),"Swing order trailed")
    stops = {k:t["original_sl"] for k,t in trades.items()}
    for event in b.moves:
        k,s = event["opened"],event["side"]
        t,new,mark = trades[k],event["new"],event["price"]
        unit = abs(t["entry"]-t["original_sl"])
        require(k<event["moved"]<=stamp(t["closed"]) and s==t["side"]
                and b.wants_trail(t["opened"]) and previous.replay_price(clock,event["moved"],-s)==mark
                and stops[k]==event["old"] and s*(new-stops[k])>EPS
                and s*(new-t["entry"])+EPS>=b.slip+b.fee
                and s*(mark-t["entry"])+EPS>=b.policy_rule.trigger*unit
                and s*(mark-new)+EPS>=b.policy_rule.distance*event["atr"]
                and min(s*(mark-new),s*(t["tp"]-mark))>=.20-EPS,"Invalid stop change")
        stops[k] = new
    require(all(t["sl"]==stops[k] for k,t in trades.items()),"Missing stop change")
    r["tightened"] = sum(t["sl"]!=t["original_sl"] for t in b.ledger)
    r["eligible_trades"] = sum(t["trail_eligible"] for t in b.ledger)
    r["trail_updates"] = b.trail_updates
    return {**tag,**r,**measure(b,opts,tag,events)},b


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    save(name,[fields|r for r in rows],DOC)


def matched(group,index):
    """Compare only against accounts at the same risk tier, prices and timing."""
    def pairs(model):
        return [index[r["scenario"],r["sample"],model+"-"+r["code"].split("-")[-1]] for r in group]

    old = pairing(group,pairs("H01"))
    for k,v in pairing(group,pairs("H01D2")).items():
        old[k.removesuffix("_original")+"_swing"] = v
    return old


def compare(row,ref):
    require(all(abs(float(ref[k])-row[k])<1e-5 for k in
                ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk","peak_gross",
                 "trail_updates","worst_trade_pct")),"Historical control changed")


def archived_swing(raw,checks):
    """Only H01D2-P35 was previously archived on quote resamples. Check both block types."""
    refs = {(int(r["path"]),r["scenario"]):r for r in read("diagnostic-quotes",original.DOC)
            if r["code"]=="H01D2-P35"}
    require(len(refs)==96,"Archived H01D2 path coverage")
    for path,_,picks in previous.draws(raw[2]):
        if path>2:
            break
        bars,clock = build(*raw,picks,SESSIONS,FINAL)
        data = model.prepare(engine(bars,END))
        for scenario in ("main","jitter"):
            opts = settings("main")
            if scenario=="jitter":
                opts["schedule"] = previous.timing(path,data[0]["time"])
            r,_ = model.run(*data,"H01D2-P35",START,END,clock=clock,**opts)
            compare(r,refs[path,scenario])
            checks.append(dict(source="hybrid_diagnostic",code="H01D2-P35",scenario=scenario,
                               sample=path,net=r["net"],trades=r["trades"],dd_pct=r["dd_pct"]))


def controls(raw,codes,events):
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    study = engine(bars,FINAL)
    data = model.prepare(study)
    baseline = original.prepare(study)
    refs = {(r["code"],r["scenario"],r["sample"]):r for name in ("fixed","delay")
            for r in read(name,ARCHIVE) if r["code"].startswith("H01-")}
    require(len(refs)==210,"Missing archived controls")
    fixed,delay,trades,checks = [],[],[],[]

    def replay(scenario,sample,opts):
        for code in codes:
            tag = dict(study="historical",scenario=scenario,sample=sample,code=code)
            r,b = trial((data,clock),tag,TICK_START,FINAL,events,opts)
            require(r["sessions"]==15,"Historical session coverage")
            if code in CONTROLS:
                if code.startswith("H01-"):
                    ref = refs.pop((code,scenario,str(sample)))
                    source_name = "hybrid_archive"
                else:
                    ref,old = original.run(*baseline,code,TICK_START,FINAL,clock=clock,**opts)
                    source_name = "hybrid_engine"
                    require([(t["opened"],t["closed"],t["entry"],t["exit"],t["lots"]) for t in old.ledger]
                            ==[(t["opened"],t["closed"],t["entry"],t["exit"],t["lots"]) for t in b.ledger],
                            "H01D2 trades changed")
                compare(r,ref)
                checks.append(dict(source=source_name,code=code,scenario=scenario,sample=sample,
                                   net=r["net"],trades=r["trades"],dd_pct=r["dd_pct"]))
            if scenario=="main":
                trades.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]))
                              for t in b.ledger)
                print(code,r["net"],r["dd_pct"],flush=True)
            if scenario=="jitter":
                delay.append(r)
            else:
                fixed.append({**r,**opts})

    for case in SETTINGS:
        replay(case,"",settings(case))
    export("fixed",fixed)
    export("trades",trades)
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for draw,pairs in schedules(minutes):
        replay("jitter",draw,dict(**settings("main"),schedule=Schedule(pairs,labels)))
    require(not refs and len(fixed)==54 and len(delay)==576,"Missing quote controls")
    export("delay",delay)
    table = []
    for scenario,rows in (("fixed",fixed),("jitter",delay)):
        index = {(r["scenario"],r["sample"],r["code"]):r for r in rows}
        require(len(index)==len(rows),"Duplicate quote replay")
        for code in codes:
            g = [r for r in rows if r["code"]==code]
            net = [r["net"] for r in g]
            table.append(dict(code=code,scenario=scenario,runs=len(g),positive=sum(x>0 for x in net),
                median=round(median(net),6),worst=min(net),best=max(net),
                worst_dd_pct=max(r["dd_pct"] for r in g),median_dd_pct=median(r["dd_pct"] for r in g),
                flat=net.count(0),no_trades=sum(not x["trades"] for x in g),
                median_trades=median(r["trades"] for r in g),**matched(g,index)))
    save("historical-summary",table,DOC)
    print("Verified all 420 historical controls",flush=True)
    return checks


def simulate(raw,path,block,picks,events,codes):
    bars,clock = build(*raw,picks,SESSIONS,FINAL)
    data = model.prepare(engine(bars,END))
    schedule = timing(path,data[0]["time"])
    prefix = model.prepare(engine(bars,CUT)) if path<=2 else None
    out = []
    for mode in ("main","jitter"):
        opts = settings("main")
        if mode=="jitter":
            opts["schedule"] = schedule
        for code in codes:
            tag = dict(study="future",scenario=mode,sample=path,code=code)
            r,b = trial((data,clock),tag,START,END,events,opts)
            require(r["sessions"]==42,"Simulated session coverage")
            first = [t for t in b.ledger if t["closed"]<CUT]
            if prefix is not None:
                early,check = model.run(*prefix,code,START,CUT,clock=clock,**opts)
                require(check.ledger==first and early["sessions"]==21,"Future data changed earlier trades")
            usd = Counter()
            for t in b.ledger:
                usd[t["opened"]//DAY] += t["usd"]
            x,y = [round(sum(usd[t//DAY] for t in s),6) for s in (SESSIONS[:21],SESSIONS[21:])]
            require(abs(x+y-r["net"])<1e-5 and abs(1000+x+y-b.balance)<1e-5,"Cash discrepancy")
            out.append({**r,"path":path,"block":block,"first_net":x,"second_net":y,"both_positive":x>0 and y>0,
                        "first_trades":len(first),"second_trades":len(b.ledger)-len(first),
                        "up_days":sum(v>0 for v in usd.values()),"active_days":len(usd),
                        "worst_day":round(min([0.,*usd.values()]),6),
                        "best_day":round(max([0.,*usd.values()]),6),
                        "touched_4x":r["peak_closed"]>=4000,"finished_4x":b.balance>=4000})
    return out


def summarize(rows,codes):
    index = {(r["scenario"],r["sample"],r["code"]):r for r in rows}
    require(len(index)==len(rows)==COUNT*len(codes)*2,"Incomplete matrix")
    out = []
    for block in (0,1,3):
        for mode in ("main","jitter"):
            for code in codes:
                g = [r for r in rows if (mode,code)==(r["scenario"],r["code"]) and
                     (not block or r["block"]==block)]
                require(len(g)==(COUNT//2 if block else COUNT),"Unbalanced paths")
                other = [index["main" if mode=="jitter" else "jitter",r["path"],code] for r in g]
                net = [r["net"] for r in g]
                out.append(dict(code=code,scenario=mode,block=block,paths=len(g),
                    first_positive=sum(r["first_net"]>0 for r in g),
                    second_positive=sum(r["second_net"]>0 for r in g),
                    first_inactive=sum(not r["first_trades"] for r in g),
                    second_inactive=sum(not r["second_trades"] for r in g),
                    both_positive=sum(r["both_positive"] for r in g),
                    positive=sum(v>0 for v in net),flat=net.count(0),negative=sum(v<0 for v in net),
                    first_median=round(median(r["first_net"] for r in g),6),
                    second_median=round(median(r["second_net"] for r in g),6),
                    worst=min(net),median=round(median(net),6),best=max(net),
                    median_dd_pct=round(median(r["dd_pct"] for r in g),6),
                    worst_dd_pct=max(r["dd_pct"] for r in g),
                    dd20=sum(r["dd_pct"]>=20 for r in g),
                    median_trades=median(r["trades"] for r in g),
                    no_trades=sum(not r["trades"] for r in g),
                    max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                    runs_over4=sum(r["over4_ticket_loss"]>0 for r in g),
                    touched_4x=sum(r["touched_4x"] for r in g),finished_4x=sum(r["finished_4x"] for r in g),
                    both_timings=sum(a["net"]>0 and b["net"]>0 for a,b in zip(g,other)),
                    all_halves=sum(a["both_positive"] and b["both_positive"] for a,b in zip(g,other)),
                    **matched(g,index)))
    return out


def main():
    begin = time.perf_counter()
    require("MetaTrader5" not in sys.modules,"Unexpected trading SDK")
    codes = tuple(model.panel())
    require(len(set(codes))==len(codes)==9 and set(CONTROLS)<=set(codes)
            and len({x.split("-")[0] for x in codes})==3,"Incomplete selection")
    raw = source()
    rows,order,events = [],[],[]
    checks = controls(raw,codes,events)
    archived_swing(raw,checks)
    export("controls",checks)
    for path,block,picks in draws(raw[2]):
        rows.extend(simulate(raw,path,block,picks,events,codes))
        order.extend(dict(path=path,block=block,session=j,date=stamp(dest)[:10],source_date=stamp(raw[2][idx])[:10])
                     for j,(dest,idx) in enumerate(zip(SESSIONS,picks,strict=True),1))
        if path%4==0 or path==1:
            print(path,round(time.perf_counter()-begin,1),"seconds",flush=True)
    summary = summarize(rows,codes)
    for name,items in (("paths",rows),("schedule",order),("summary",summary),("overruns",events)):
        if items:
            export(name,items)
    for r in summary[:18]:
        print(r["code"],r["scenario"],r["positive"],r["both_positive"],r["median"],r["worst_dd_pct"])


def contribution():
    """Reconcile selected P35 outcomes to each original day without changing trades."""
    code = model.chosen()+"-P35"
    refs = {(int(t["path"]),t["scenario"]):t for t in read("paths",DOC) if t["code"]==code}
    require(len(refs)==COUNT*2,"Missing primary path replays")
    raw = source()
    source_days = [stamp(day)[:10] for day in raw[2]]
    rows,ledger,summary = [],[],[]
    for path,block,picks in draws(raw[2]):
        bars,clock = build(*raw,picks,SESSIONS,FINAL)
        data = model.prepare(engine(bars,END))
        for scenario in ("main","jitter"):
            opts = settings("main")
            if scenario=="jitter":
                opts["schedule"] = timing(path,data[0]["time"])
            r,b = model.run(*data,code,START,END,clock=clock,**opts)
            compare(r,refs.pop((path,scenario)))
            pnl,trades = Counter(),Counter()
            for t in b.ledger:
                session = SESSIONS.index(t["opened"]//DAY*DAY)
                d = source_days[picks[session]]
                pnl[d] += t["usd"]
                trades[d] += 1
                ledger.append(dict(code=code,path=path,scenario=scenario,session=session+1,
                    date=stamp(t["opened"])[:10],source_day=d,source_time=stamp(t["opened"])[11:],
                    side=t["side"],reason=t["reason"],net=round(t["usd"],6)))
            require(abs(sum(pnl.values())-r["net"])<1.e-5,"Attribution discrepancy")
            rows.append(dict(code=code,path=path,scenario=scenario,net=r["net"],
                             **{d:round(pnl[d],6) for d in source_days}))
        if path%12==0:
            print("Attribution",path,flush=True)
    require(not refs,"Missing accounts")
    for scenario in ("main","jitter"):
        group = [r for r in rows if r["scenario"]==scenario]
        total = sum(r["net"] for r in group)
        order = sorted(source_days,key=lambda d:-sum(r[d] for r in group))
        for rank,d in enumerate(order,1):
            part = [r for r in ledger if r["scenario"]==scenario and r["source_day"]==d]
            net = sum(r[d] for r in group)
            minus = [round(r["net"]-r[d],6) for r in group]
            cumulative = [round(r["net"]-sum(r[k] for k in order[:rank]),6) for r in group]
            summary.append(dict(code=code,scenario=scenario,rank=rank,source_day=d,
                trades=len(part),source_minutes=len({r["source_time"] for r in part}),
                paths_traded=len({r["path"] for r in part}),profitable_trades=sum(t["net"]>0 for t in part),
                net=round(net,6),total_net=round(total,6),share_pct=round(100*net/total,6) if total else None,
                without_day_positive=sum(v>0 for v in minus),without_day_median=round(median(minus),6),
                without_top_days_positive=sum(v>0 for v in cumulative),
                without_top_days_median=round(median(cumulative),6)))
    export("attribution",rows)
    export("attribution-trades",ledger)
    export("attribution-summary",summary)


def exclude_top():
    """Post hoc sensitivity. Keep each path intact and suppress entries on its top source dates."""
    code = model.chosen()+"-P35"
    stats = read("attribution-summary",DOC)
    order = {mode:[r["source_day"] for r in stats if r["scenario"]==mode][:3] for mode in ("main","jitter")}
    require(order["main"]==order["jitter"],"Different contributor ranking")
    raw = source()
    days = [stamp(d)[:10] for d in raw[2]]
    accounts,summary = [],[]
    for path,block,picks in draws(raw[2]):
        bars,clock = build(*raw,picks,SESSIONS,FINAL)
        data = model.prepare(engine(bars,END))
        delays = timing(path,data[0]["time"])
        for mode in order:
            opts = settings("main")
            if mode=="jitter":
                opts["schedule"] = delays
            for rank in (1,2,3):
                dates = order[mode][:rank]
                omit = tuple(d//DAY for d,i in zip(SESSIONS,picks,strict=True) if days[i] in dates)
                tag = dict(study="followup",scenario=mode,sample=path,code=code)
                r,b = trial((data,clock),tag,START,END,[],dict(**opts,omit=omit))
                require(all(t["opened"]//DAY not in omit for t in b.ledger),"Excluded trade")
                first = sum(t["usd"] for t in b.ledger if t["opened"]<CUT)
                second = sum(t["usd"] for t in b.ledger if t["opened"]>=CUT)
                accounts.append(dict(**r,excluded=rank,dates=" ".join(dates),sessions_omitted=len(omit),
                                     first_net=round(first,6),second_net=round(second,6)))
        if path%12==0:
            print("Excluded days",path,flush=True)
    for mode in order:
        for rank in (1,2,3):
            g = [r for r in accounts if r["scenario"]==mode and r["excluded"]==rank]
            require(len(g)==COUNT,"Missing followup")
            summary.append(dict(code=code,scenario=mode,excluded=rank,dates=g[0]["dates"],
                positive=sum(r["net"]>0 for r in g),inactive=sum(not r["trades"] for r in g),
                both_positive=sum(r["first_net"]>0 and r["second_net"]>0 for r in g),
                median_net=round(median(r["net"] for r in g),6),median_trades=median(r["trades"] for r in g),
                median_dd=round(median(r["dd_pct"] for r in g),6)))
    export("exclude-top",accounts)
    export("exclude-top-summary",summary)


if __name__=="__main__":
    if sys.argv[1:]==["--exclude-top"]:
        exclude_top()
    elif sys.argv[1:]==["--attribution"]:
        contribution()
    else:
        main()
