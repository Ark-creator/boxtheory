"""Frozen U04 comparison on the original quote archive and fresh paired resamples."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from m1_u04adaptive import DOC as OUT,prepare,run,panel
from m1_exposure4_quotes import DOC as ARCHIVE,METRICS,EPS
from m1_limits_rules import volume
from m1_u04future_quotes import draws as recent
from m1_lab import DAY,FINAL,TICK_START,engine,read,require,stamp
from m1_robust_quotes import Schedule,SETTINGS,settings,schedules
from m1_scenarios_quotes import SESSIONS,build,source,save
from m1_climate_quotes import draws as climate
from m1_scenarios_quotes import draws as scenarios
from m1_stability_blocks import draws as stability

DOC = OUT/"quotes"
ORIGINAL = ("U04-P20","U04-P35","U04-P40")
SEED = 2026122717
COUNT = 48
START,CUT,END = SESSIONS[0],SESSIONS[21],SESSIONS[-1]+DAY


def draws(days):
    rng = np.random.default_rng(SEED)
    seen = {tuple(p) for source_draw in (scenarios,climate) for _,p in source_draw(days)}
    seen.update(tuple(p) for _,_,p,_,_ in stability(days))
    seen.update(tuple(p) for _,_,p in recent(days))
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


def measure(book,opts,tag,events):
    """Rebuild submitted size without knowing fill quotes. Audit the realized path."""
    profile = book.profile
    require(profile.name==tag["code"].split("-")[-1],"Unexpected risk profile")
    capped = tag["code"] not in ORIGINAL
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
        if capped:
            require(t["gross_at_order"]<=6+EPS,"Exceeded gross notional limit")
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


def trial(ctx,tag,start,end,events,opts):
    data,clock = ctx
    code = tag["code"]
    r,b = run(*data,code,start,end,clock=clock,**opts)
    require(r["code"]==code and r["trades"]==r["buys"]+r["sells"]==len(b.ledger) and
            all(start<=t["opened"]<=t["closed"]<end for t in b.ledger) and
            abs(sum(t["usd"] for t in b.ledger)-r["net"])<1e-5 and
            b.initial==1000 and b.leverage==500 and not b.active,"Incomplete account")
    trades = {stamp(t["opened"]):t for t in b.ledger}
    stops = {k:t["original_sl"] for k,t in trades.items()}
    for event in b.moves:
        k,s = event["opened"],event["side"]
        t,new,mark = trades[k],event["new"],event["price"]
        unit = abs(t["entry"]-t["original_sl"])
        require(k<event["moved"]<=stamp(t["closed"]) and s==t["side"]
                and stops[k]==event["old"] and s*(new-stops[k])>EPS
                and s*(new-t["entry"])+EPS>=b.slip+b.fee
                and s*(mark-t["entry"])+EPS>=b.policy_rule.trigger*unit
                and s*(mark-new)+EPS>=b.policy_rule.distance*event["atr"]
                and min(s*(mark-new),s*(t["tp"]-mark))>=.20-EPS,"Invalid stop change")
        stops[k] = new
    require(all(t["sl"]==stops[k] for k,t in trades.items()),"Missing stop change")
    r["tightened"] = sum(t["sl"]!=t["original_sl"] for t in b.ledger)
    r["trail_updates"] = b.trail_updates
    return {**tag,**r,**measure(b,opts,tag,events)},b


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    save(name,[fields|r for r in rows],DOC)


def pairing(g,baseline):
    require(len(g)==len(baseline),"Missing profile pairs")
    delta = [round(a["net"]-b["net"],6) for a,b in zip(g,baseline)]
    return dict(ahead_original=sum(d>0 for d in delta),tied_original=delta.count(0),
                median_delta=round(median(delta),6),
                lower_dd=sum(a["dd_pct"]<b["dd_pct"] for a,b in zip(g,baseline)),
                joint_original=sum(a["net"]>b["net"] and a["dd_pct"]<b["dd_pct"]
                                   for a,b in zip(g,baseline)))


def controls(raw,codes,events):
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    data = prepare(engine(bars,FINAL))
    refs = {(r["code"],r["scenario"],r["sample"]):r for name in ("fixed","delay")
            for r in read(name,ARCHIVE) if r["code"] in ORIGINAL and r["scenario"]!="extra"}
    fixed,delay,trades = [],[],[]

    def replay(scenario,sample,opts):
        for code in codes:
            tag = dict(study="historical",scenario=scenario,sample=sample,code=code)
            r,b = trial((data,clock),tag,TICK_START,FINAL,events,opts)
            require(r["sessions"]==15,"Historical session coverage")
            if code in ORIGINAL:
                ref = refs.pop((code,scenario,str(sample)))
                require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                            ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk",
                             "max_ticket_loss","max_open_fill")),"Historical control changed")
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
    require(not refs and len(fixed)==36 and len(delay)==384,"Missing quote controls")
    export("delay",delay)
    table = []
    for scenario,rows in (("fixed",fixed),("jitter",delay)):
        index = {(r["scenario"],r["sample"],r["code"]):r for r in rows}
        require(len(index)==len(rows),"Duplicate quote replay")
        for code in codes:
            g = [r for r in rows if r["code"]==code]
            base = "U04-"+code.split("-")[-1]
            ref = [index[r["scenario"],r["sample"],base] for r in g]
            net = [r["net"] for r in g]
            table.append(dict(code=code,scenario=scenario,runs=len(g),positive=sum(x>0 for x in net),
                median=round(median(net),6),worst=min(net),best=max(net),
                worst_dd_pct=max(r["dd_pct"] for r in g),median_dd_pct=median(r["dd_pct"] for r in g),
                median_trades=median(r["trades"] for r in g),**pairing(g,ref)))
    save("historical-summary",table,DOC)
    print("Verified all 210 historical U04 controls",flush=True)


def simulate(raw,path,block,picks,events,codes):
    bars,clock = build(*raw,picks,SESSIONS,FINAL)
    data = prepare(engine(bars,END))
    schedule = timing(path,data[0]["time"])
    prefix = prepare(engine(bars,CUT)) if path<=2 else None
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
                early,check = run(*prefix,code,START,CUT,clock=clock,**opts)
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
    index = {(r["path"],r["scenario"],r["code"]):r for r in rows}
    require(len(index)==len(rows)==COUNT*len(codes)*2,"Incomplete matrix")
    out = []
    for block in (0,1,3):
        for mode in ("main","jitter"):
            for code in codes:
                g = [r for r in rows if (mode,code)==(r["scenario"],r["code"]) and
                     (not block or r["block"]==block)]
                require(len(g)==(COUNT//2 if block else COUNT),"Unbalanced paths")
                ref = [index[r["path"],mode,"U04-"+code.split("-")[-1]] for r in g]
                other = [index[r["path"],"main" if mode=="jitter" else "jitter",code] for r in g]
                net = [r["net"] for r in g]
                out.append(dict(code=code,scenario=mode,block=block,paths=len(g),
                    first_positive=sum(r["first_net"]>0 for r in g),
                    second_positive=sum(r["second_net"]>0 for r in g),
                    both_positive=sum(r["both_positive"] for r in g),
                    positive=sum(v>0 for v in net),flat=net.count(0),negative=sum(v<0 for v in net),
                    first_median=round(median(r["first_net"] for r in g),6),
                    second_median=round(median(r["second_net"] for r in g),6),
                    worst=min(net),median=round(median(net),6),best=max(net),
                    median_dd_pct=round(median(r["dd_pct"] for r in g),6),
                    worst_dd_pct=max(r["dd_pct"] for r in g),
                    dd20=sum(r["dd_pct"]>=20 for r in g),
                    median_trades=median(r["trades"] for r in g),
                    max_ticket_loss=max(r["max_ticket_loss"] for r in g),
                    runs_over4=sum(r["over4_ticket_loss"]>0 for r in g),
                    touched_4x=sum(r["touched_4x"] for r in g),finished_4x=sum(r["finished_4x"] for r in g),
                    both_timings=sum(a["net"]>0 and b["net"]>0 for a,b in zip(g,other)),
                    all_halves=sum(a["both_positive"] and b["both_positive"] for a,b in zip(g,other)),
                    **pairing(g,ref)))
    return out


def main():
    begin = time.perf_counter()
    codes = tuple(panel())
    require(len(set(codes))==len(codes)==6 and set(ORIGINAL)<=set(codes),"Incomplete selection")
    raw = source()
    rows,order,events = [],[],[]
    controls(raw,codes,events)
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
    for r in summary[:12]:
        print(r["code"],r["scenario"],r["positive"],r["both_positive"],r["median"],r["worst_dd_pct"])


if __name__=="__main__":
    main()
