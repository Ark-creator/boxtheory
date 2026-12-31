"""U04, G15, G15D4 and selected blend on the original quote archive and fresh paired resamples."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
import time
from hashlib import sha256


def offline(event,args):
    """The replay only consumes local archives and never needs the trading SDK."""
    if (event=="import" and args[0]=="MetaTrader5") or event=="socket.connect":
        raise RuntimeError("Offline quote replay encountered a remote access attempt")


if __name__=="__main__":
    sys.addaudithook(offline)

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from m1_u04blend import DOC as OUT,prepare,run,panel,gate,weight,branch,trailing
from m1_u04adaptive_quotes import EPS,draws as adaptive,pairing,METRICS
from m1_hybrid_quotes import draws as hybrid,replay_price
from m1_u04shield_quotes import DOC as ARCHIVE,draws as shield
from m1_swingentry_quotes import draws as swing
from m1_limits_rules import volume
from m1_u04future_quotes import draws as recent
from m1_lab import DAY,FINAL,TICK_START,engine,read,require,stamp
from m1_robust_quotes import Schedule,SETTINGS,settings,schedules
from m1_scenarios_quotes import SESSIONS,build,source,save
from m1_climate_quotes import draws as climate
from m1_scenarios_quotes import draws as scenarios
from m1_stability_blocks import draws as stability

DOC = OUT/"quotes"
CONTROLS = tuple(f"{model}-{tier}" for model in ("U04","G15") for tier in ("P20","P35","P40"))
SEED = 2026122759
COUNT = 48
START,CUT,END = SESSIONS[0],SESSIONS[21],SESSIONS[-1]+DAY


def fingerprint(days,picks):
    values = ",".join(stamp(days[i])[:10] for i in picks)
    return sha256(values.encode("ascii")).hexdigest()


def draws(days):
    """Pair three source-week rotations for equal weekday coverage in each design."""
    rng = np.random.default_rng(SEED)
    seen = {fingerprint(days,p) for source_draw in (scenarios,climate) for _,p in source_draw(days)}
    seen.update(fingerprint(days,p) for _,_,p,_,_ in stability(days))
    for source_draw in (recent,adaptive,hybrid,swing):
        seen.update(fingerprint(days,p) for _,_,p in source_draw(days))
    seen.update(digest for _,_,_,_,digest in shield(days))
    require(len(days)==15 and len(SESSIONS)==42 and SESSIONS[4]-SESSIONS[3]==4*DAY,
            "Unexpected holiday split")
    starts = {j:[k for k,d in enumerate(days) if (d-t)%(7*DAY)==0] for j,t in enumerate(SESSIONS)}
    require(all(len(x)==3 for x in starts.values()),"Incomplete weekday sample")
    for batch in range(8):
        by_design = {}
        for block in (3,5):
            for _ in range(5000):
                # First four days each on either side of the holiday, six complete
                # Friday-Thursday windows, and four remaining sessions at the end.
                lengths = [4,4]
                assignment = list(map(int,rng.choice(3,2,replace=False)))
                if block==5:
                    groups = list(map(int,rng.permutation([0,0,1,1,2,2])))
                    if any(x==y for x,y in zip(groups,groups[1:])):
                        continue
                    if len(set(zip(groups,groups[1:])))<5:
                        continue
                    lengths.extend([5]*6)
                    assignment.extend(groups)
                else:
                    for _ in range(6):
                        lengths.extend((3,2) if rng.integers(2) else (2,3))
                        assignment.extend(map(int,rng.choice(3,2,replace=False)))
                lengths.append(4)
                assignment.append(int(rng.integers(3)))
                picks = []
                for size,week in zip(lengths,assignment,strict=True):
                    start = starts[len(picks)][week]
                    require((start%5)+size<=5,"Attempted to wrap source dates")
                    picks.extend(range(start,start+size))
                counts = Counter(picks)
                if len(counts)!=len(days) or max(counts.values())>4:
                    continue
                if any(picks[i:i+5]==picks[i+5:i+10] for i in range(8,34,5)):
                    continue
                variants = [tuple((k+5*offset)%15 for k in picks) for offset in range(3)]
                hashes = [fingerprint(days,p) for p in variants]
                if seen.intersection(hashes):
                    continue
                seen.update(hashes)
                break
            else:
                raise RuntimeError("Insufficient balanced paths")
            by_design[block] = [(variant,lengths,digest)
                                for variant,digest in zip(variants,hashes,strict=True)]
        for rotation in range(3):
            for block in (3,5):
                path = 6*batch+2*rotation+(1 if block==3 else 2)
                picks,lengths,digest = by_design[block][rotation]
                require(all((days[k]-t)%(7*DAY)==0 for k,t in zip(picks,SESSIONS,strict=True)),
                        "Weekday mismatch")
                pos = 0
                for n in lengths:
                    require(picks[pos:pos+n]==tuple(range(picks[pos],picks[pos]+n)),"Noncontiguous segment")
                    pos += n
                yield path,block,picks,lengths,digest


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
    limit = book.limit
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
        if limit:
            require(t["gross_at_order"]<=limit+EPS,"Exceeded gross notional limit")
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
    for request in b.requests:
        if request["status"]=="filled":
            label,s = request["minute"],request["side"]
            require(replay_price(clock,label,s,request["decision_ms"])==request["quote"]
                    and replay_price(clock,label,s,request["arrival_ms"])==request["fill_quote"],
                    "Request or arrival quote mismatch")
            if b.protection:
                t = trades[label]
                cost = abs(request["quote"]-replay_price(clock,label,-s,request["decision_ms"]))+2*b.slip+b.fee
                context = b.info[t["opened"]]
                factor = weight(b.protection,context,s,cost,t["basis"],t["order_peak"])
                if b.blend:
                    selected = branch(b.blend,context,s,cost)
                    require(selected==t["branch"] and t["trail_eligible"]==trailing(b.blend,selected),
                            "Route or trailing decision changed in transit")
                require(not gate(b.protection,context,s,cost)
                        and t["factor"]==factor and t["ceiling"]==4*factor
                        and t["gross_at_order"]<=t["ceiling"]+EPS
                        and t["tier"]<=t["original_tier"]*factor+EPS,
                        "Decision-time gate or position limit changed")
    stops = {k:t["original_sl"] for k,t in trades.items()}
    for event in b.moves:
        k,s = event["opened"],event["side"]
        t,new,mark = trades[k],event["new"],event["price"]
        unit = abs(t["entry"]-t["original_sl"])
        require(k<event["moved"]<=stamp(t["closed"]) and s==t["side"]
                and b.wants_trail(t["opened"]) and replay_price(clock,event["moved"],-s)==mark
                and stops[k]==event["old"] and s*(new-stops[k])>EPS
                and s*(new-t["entry"])+EPS>=b.slip+b.fee
                and s*(mark-t["entry"])+EPS>=b.policy_rule.trigger*unit
                and s*(mark-new)+EPS>=b.policy_rule.distance*event["atr"]
                and min(s*(mark-new),s*(t["tp"]-mark))>=.20-EPS,"Invalid stop change")
        stops[k] = new
    require(all(t["sl"]==stops[k] for k,t in trades.items()),"Missing stop change")
    r["tightened"] = sum(t["sl"]!=t["original_sl"] for t in b.ledger)
    r["eligible_trades"] = sum(b.wants_trail(t["opened"]) for t in b.ledger)
    r["trail_updates"] = b.trail_updates
    r["gross_limit"] = b.limit
    return {**tag,**r,**measure(b,opts,tag,events)},b


def export(name,rows):
    fields = dict.fromkeys(k for r in rows for k in r)
    save(name,[fields|r for r in rows],DOC)


def matched(group,index):
    """Compare only against accounts at the same risk tier, prices and timing."""
    def pairs(model):
        return [index[r["scenario"],r["sample"],model+"-"+r["code"].split("-")[-1]] for r in group]

    old = pairing(group,pairs("U04"))
    for base in ("G15","G15D4"):
        for k,v in pairing(group,pairs(base)).items():
            old[k.removesuffix("_original")+"_"+base.lower()] = v
    return old


def controls(raw,codes,events):
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    data = prepare(engine(bars,FINAL))
    refs = {(r["code"],r["scenario"],r["sample"]):r for name in ("fixed","delay")
            for r in read(name,ARCHIVE) if r["code"] in CONTROLS}
    refs.update({(r["code"],r["scenario"],r["sample"]):r for r in read("diagnostic-quotes",ARCHIVE.parent)
                 if r["code"]=="G15D4-P35"})
    require(len(refs)==485,"Missing archived controls")
    fixed,delay,trades = [],[],[]

    def replay(scenario,sample,opts):
        for code in codes:
            tag = dict(study="historical",scenario=scenario,sample=sample,code=code)
            r,b = trial((data,clock),tag,TICK_START,FINAL,events,opts)
            require(r["sessions"]==15,"Historical session coverage")
            if code in CONTROLS or (code=="G15D4-P35" and scenario in ("main","jitter")):
                ref = refs.pop((code,scenario,str(sample)))
                require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                            ("net","trades","buys","sells","dd_pct","cost_usd","peak_risk",
                             "max_ticket_loss","max_open_fill","peak_gross","trail_updates","tightened")),"Historical control changed")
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
    require(not refs and len(fixed)==72 and len(delay)==768,"Missing quote controls")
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
    print("Verified all 485 historical controls",flush=True)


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
    index = {(r["scenario"],r["sample"],r["code"]):r for r in rows}
    require(len(index)==len(rows)==COUNT*len(codes)*2,"Incomplete matrix")
    out = []
    for block in (0,3,5):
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
    codes = tuple(panel())
    require(len(set(codes))==len(codes)==12 and set(CONTROLS)<=set(codes)
            and len({x.split("-")[0] for x in codes})==4,"Incomplete selection")
    raw = source()
    rows,order,events = [],[],[]
    controls(raw,codes,events)
    for path,block,picks,lengths,digest in draws(raw[2]):
        rows.extend(dict(r,sha256=digest) for r in simulate(raw,path,block,picks,events,codes))
        j = 0
        for segment,n in enumerate(lengths,1):
            for k in range(n):
                order.append(dict(path=path,block=block,session=j+1,date=stamp(SESSIONS[j])[:10],
                                  source_date=stamp(raw[2][picks[j]])[:10],segment=segment,
                                  segment_length=n,offset=k+1,sha256=digest))
                j += 1
        if path%4==0 or path==1:
            print(path,round(time.perf_counter()-begin,1),"seconds",flush=True)
    summary = summarize(rows,codes)
    counts = []
    for block in (0,3,5):
        for day in raw[2]:
            d = stamp(day)[:10]
            group = [r for r in order if (not block or block==r["block"]) and r["source_date"]==d]
            counts.append(dict(block=block,source_date=d,uses=len(group),
                               paths=len({r["path"] for r in group})))
    for block in (0,3,5):
        for weekday in set(x//DAY%7 for x in raw[2]):
            subset = [stamp(t)[:10] for t in raw[2] if t//DAY%7==weekday]
            require(len({x["uses"] for x in counts if x["block"]==block
                         and x["source_date"] in subset})==1,"Unequal weekday counts")
    export("source-counts",counts)
    for name,items in (("paths",rows),("schedule",order),("summary",summary),("overruns",events)):
        if items:
            export(name,items)
    for r in summary[:24]:
        print(r["code"],r["scenario"],r["positive"],r["both_positive"],r["median"],r["worst_dd_pct"])


def omit_dates():
    """Leave each historical session disabled, retaining all quotes and signal history."""
    raw = source()
    days = raw[2]
    bars,clock = build(*raw,range(len(days)),days,TICK_START)
    data = prepare(engine(bars,FINAL))
    codes = tuple(c for c in panel() if c.endswith("-P35"))
    index = {(r["code"],r["scenario"],r["sample"]):r for name in ("fixed","delay")
             for r in read(name,DOC) if r["code"] in codes and r["scenario"] in ("main","jitter")}
    require(len(index)==4*65,"Missing baseline quote outcomes")
    rows,events = [],[]
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}

    def replay(mode,sample,opts):
        for code in codes:
            ref = index[code,mode,str(sample)]
            for day in days:
                tag = dict(study="omit",code=code,scenario=mode,sample=sample,omitted=stamp(day)[:10])
                r,_ = trial((data,clock),tag,TICK_START,FINAL,events,dict(**opts,omit=(day//DAY,)))
                require(r["sessions"]==15,"Removed price history")
                rows.append(dict(**r,base_net=float(ref["net"]),base_trades=int(ref["trades"]),
                    base_dd_pct=float(ref["dd_pct"]),delta=round(r["net"]-float(ref["net"]),6),
                    changed_sign=(r["net"]>0)!=(float(ref["net"])>0)))
    replay("main","",settings("main"))
    for draw,pairs in schedules(minutes):
        replay("jitter",draw,dict(**settings("main"),schedule=Schedule(pairs,labels)))
        if draw%8==0:
            print("Omissions through jitter",draw,flush=True)
    require(len(rows)==len(index)*len(days),"Missing omitted dates")
    table = []
    for code in codes:
        for mode in ("main","jitter"):
            for d in days:
                omitted = stamp(d)[:10]
                g = [r for r in rows if (r["code"],r["scenario"],r["omitted"])==(code,mode,omitted)]
                require(len({r["sample"] for r in g})==len(g)==(1 if mode=="main" else 64),"Missing pairs")
                net = [r["net"] for r in g]
                delta = [r["delta"] for r in g]
                table.append(dict(code=code,scenario=mode,omitted=omitted,runs=len(g),
                    positive=sum(x>0 for x in net),flat=net.count(0),no_trades=sum(not r["trades"] for r in g),
                    median=round(median(net),6),median_delta=round(median(delta),6),
                    best=max(net),worst=min(net),median_trades=median(r["trades"] for r in g),
                    median_dd_pct=median(r["dd_pct"] for r in g),worst_dd_pct=max(r["dd_pct"] for r in g),
                    changes=sum(d!=0 for d in delta),changed_sign=sum(r["changed_sign"] for r in g)))
    export("omissions",rows)
    export("omission-summary",table)


if __name__=="__main__":
    if sys.argv[1:]==["--omit"]:
        omit_dates()
    else:
        main()
