"""Read-only comparison of pinned MT5 M1 bars, bid/ask quotes and frontier signals."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_execution_2025 as old
from m1_execution_data import DAY, EXT_END, FINAL, TICK_START, PERIOD, frames, history, label
from m1_history_extension import load_extension
from m1_frontier import CODES, DOC as FRONTIER, pace, prepare, run
from m1_frontier_protect import CASES, options
from m1_lab import QuoteClock, ROOT, engine, read, require, stamp
from m1_scenarios_quotes import build

DOC = ROOT/"docs/research/m1-stability-mt5-2026-12-27/data"
ALL = tuple(dict.fromkeys((*CODES,*CASES)))
PRINCIPAL = ("U01B","U01A","T01A","T01","B02","B18","U04")


def save(file,rows):
    pace.save(file,rows,DOC)


def signals(m,inputs,code,start,end):
    args,plans,meta = inputs[code]
    ts = m["time"]
    return {int(ts[i]):(p,meta[int(ts[i])],int(ts[i]) in args[2],int(ts[i]) in args[3])
            for i,p in plans.items() if start<=ts[i]<end}


def indicators(study,name):
    f = study.f
    m,i = f.m,f.i
    t = m["time"][i]
    days = np.unique(m["time"]//DAY)
    require(len(i)==len(days)*600 and np.all(t-m["time"][i-201]==201*60),"M1 continuity")
    for k,index in (("H1",f.j),("H4",f.k),("D1",f.d)):
        # Verify each reference is the last fully closed higher-timeframe bar.
        times = f.bars[k]["time"]
        require(np.array_equal(np.searchsorted(times,t-PERIOD[k],side="right"),index)
                and np.min(index)>0,"Open higher-frame reference")
    for n in (5,15,30):
        end = t//(n*60)*(n*60)
        j = np.searchsorted(m["time"],end)
        require(np.all(m["time"][j-n]==end-60*n) and np.all(m["time"][j-1]==end-60) and
                np.array_equal(np.sign(m["close"][j-1]-m["open"][j-n]),study.model.body[n]),
                "Misaligned confirmation candle")
    atr = np.zeros(len(i))
    for lag in range(14,0,-1):
        prev = m["close"][i-lag-1]
        atr += np.maximum(m["high"][i-lag],prev)-np.minimum(m["low"][i-lag],prev)
    require(np.allclose(f.atr,atr/14,atol=5.1e-9,rtol=0) and
            np.array_equal(m["close"][i-1],f.c),"ATR or M1 close")
    return dict(period=name,sessions=len(days),minutes=len(m),decision_minutes=len(i),
                first=stamp(m["time"][0]),last=stamp(m["time"][-1]),
                min_h1=int(min(f.j)),min_h4=int(min(f.k)),min_d1=int(min(f.d)),
                misaligned_decisions=0)


def perturb(study,inputs,cut):
    # Change every still-open or future bar independently on every timeframe.
    bars = {}
    for k,original in study.f.bars.items():
        x = original.copy()
        unclosed = x["time"]+PERIOD[k]>cut
        for field in ("open","high","low","close"):
            x[field][unclosed] += 225.
        bars[k] = x
    m,other = prepare(engine(bars,int(study.f.m["time"][-1])+60))
    for code in CODES:
        require(signals(m,inputs,code,0,cut+1)==signals(m,other,code,0,cut+1),
                "Current or future data affected an earlier signal")


def archive():
    old_st,_,_,audit = old.history(np.load(old.CACHE,allow_pickle=False))
    older = indicators(old_st,"2025 eligible")
    m,data = prepare(old_st)
    keys = sorted(signals(m,data,"B02",0,old.END))
    perturb(old_st,data,keys[len(keys)//2])
    print("Older",older,len(audit["excluded"]),flush=True)
    del old_st,data,m
    bars,_ = load_extension()
    study = engine(bars,EXT_END)
    full = indicators(study,"2026 continuous")
    m,data = prepare(study)
    keys = sorted(signals(m,data,"B02",0,EXT_END))
    perturb(study,data,keys[len(keys)//2])
    common = {c:signals(m,data,c,TICK_START,EXT_END) for c in CODES}
    print("Full",full,flush=True)
    return [older,full],common,bars["M1"][bars["M1"]["time"]>=TICK_START]


def rebuild(m,tape):
    ms,bid,ask = (tape[f] for f in ("time_msc","bid","ask"))
    minute = ms//60000*60
    ix = np.flatnonzero(np.r_[True,np.diff(minute)!=0])
    end = np.r_[ix[1:],len(ms)]
    require(np.array_equal(minute[ix],m["time"]),"Unmatched quote minute")
    changed = np.r_[True,bid[1:]!=bid[:-1]]
    changed[ix] = True
    out = np.zeros_like(m)
    out["time"] = minute[ix]
    out["open"],out["close"] = bid[ix],bid[end-1]
    out["high"],out["low"] = np.maximum.reduceat(bid,ix),np.minimum.reduceat(bid,ix)
    out["tick_volume"] = np.add.reduceat(changed,ix)
    out["spread"] = np.minimum.reduceat(np.rint(100*(ask-bid)),ix)
    for k in ("open","high","low","close","tick_volume"):
        require(np.array_equal(out[k],m[k]),f"Mismatch {k}")
    rows,anomalies = [],[]
    times = m["time"]
    for j in np.flatnonzero(out["spread"]!=m["spread"]):
        anomalies.append(dict(minute=stamp(times[j]),m1_spread=m["spread"][j]/100,
                              minimum_spread=out["spread"][j]/100))
    for d in np.unique(times//DAY):
        mask = times//DAY==d
        entry = mask & (times%DAY>=9*3600) & (times%DAY<19*3600)
        l,h = np.searchsorted(ms,[d*DAY*1000,(d+1)*DAY*1000])
        lag = ms[ix]-times*1000
        require(int(entry.sum())==600,"Missing session opportunities")
        rows.append(dict(date=stamp(d*DAY)[:10],common=d*DAY<EXT_END,minutes=int(mask.sum()),
                    quotes=int(h-l),max_intraday_gap_ms=int(np.diff(ms[l:h]).max()),
                    decision_minutes=int(entry.sum()),max_first_quote_ms=int(lag[entry].max()),
                    first_after_10s=int((lag[entry]>=10000).sum()),
                    spread_disagreements=int((m["spread"][mask]!=out["spread"][mask]).sum()),
                    time_or_bid_ohlc_mismatch=0))
    save("coverage",rows)
    if anomalies:
        save("spread-check",anomalies)
    print("Spread anomalies",anomalies,flush=True)
    return out


class FlatSpread:
    """Preserve intraminute bid and execution order, replace only the ask."""
    def __init__(self,tape):
        self.tape = tape

    def __getitem__(self,k):
        if k=="time_msc":
            return self.tape[k]
        q = self.tape[k]
        return dict(time_msc=q["time_msc"],bid=q["bid"],ask=np.round(q["bid"]+.22,2))


def compare_signals(common,original,quote,rebuilt,source):
    m,inputs = quote
    rows = []
    for code in CODES:
        full = signals(m,inputs,code,TICK_START,FINAL)
        original_full = signals(*original,code,TICK_START,FINAL)
        rebuilt_full = signals(*rebuilt,code,TICK_START,FINAL)
        require(full==original_full==rebuilt_full and
                {t:v for t,v in full.items() if t<EXT_END}==common[code],
                "Different setups, volatility labels, hot or strong flags")
        rows.append(dict(code=code,common_signals=len(common[code]),all_signals=len(full),
                         buys=sum(x[0].side==1 for x in full.values()),mismatches=0))
    save("signals",rows)
    # Every B02-family signal must survive cutting history at the decision open.
    keys = sorted(signals(m,inputs,"B02",TICK_START,FINAL))
    for cut in keys:
        prefix = source[source["time"]<=cut].copy()
        for field in ("open","high","low","close"):
            prefix[field][-1] += 225.
        other = prepare(engine(frames(prefix,TICK_START),cut+60))
        for code in CODES:
            require(signals(m,inputs,code,cut,cut+1)==signals(*other,code,cut,cut+1),
                    "Signal changed under truncation")
    print("Verified prefix decisions",len(keys),flush=True)
    return keys


def match(books,a,b):
    def keys(book):
        return {(t["opened"],t["side"]):t for t in book.ledger}
    left,right = keys(books[a]),keys(books[b])
    n = left.keys() & right.keys()
    return dict(shared=len(n),removed=len(left)-len(n),added=len(right)-len(n),
                changed_exit=sum(left[k]["closed"]!=right[k]["closed"] or
                                 left[k]["reason"]!=right[k]["reason"] for k in n),
                changed_size=sum(left[k]["lots"]!=right[k]["lots"] for k in n))


def compare_runs(archive,clock,real,synthetic):
    refs = {r["code"]:r for r in read("controls",FRONTIER/"quotes") if r["scenario"]=="main"}
    refs.update({r["code"]:r for r in read("recheck",FRONTIER/"exits") if r["phase"]=="main"})
    result,deltas,signals_changed,repriced = [],[],[],[]
    m,inputs = archive
    for end in (EXT_END,FINAL):
        for code in ALL:
            options_by_code = options(code) if len(code)>3 else {}
            model = code[:3]
            plans = signals(m,inputs,model,TICK_START,end)
            modes = {"m1":{},"fixed_ticks":dict(clock=synthetic),"instant":dict(clock=real),
                     "delayed":dict(clock=real,pre=150,wire=250)}
            books = {}
            for name,extra in modes.items():
                r,b = run(m,inputs,model,TICK_START,end,**extra,**options_by_code)
                books[name] = b
                if name=="delayed" and end==FINAL:
                    ref = refs[code]
                    require(all(abs(float(ref[k])-r[k])<1e-6 for k in ("trades","net","dd_pct")),
                            "Changed historical quote replay")
                    replay,ctrl = run(m,inputs,model,TICK_START,end,clock=clock,pre=150,wire=250,
                                      **options_by_code)
                    require(ctrl.ledger==b.ledger and replay==r,"Tape path differs from source")
                result.append(dict(code=code,sessions=r["sessions"],mode=name,signals=len(plans),
                              trades=r["trades"],net=r["net"],dd_pct=r["dd_pct"],
                              refreshed=sum(t["refreshed"] for t in b.ledger),
                              refresh_rejects=r["refresh_rejects"]))
            for a,b in (("m1","fixed_ticks"),("fixed_ticks","instant"),("instant","delayed")):
                deltas.append(dict(code=code,sessions=r["sessions"],before=a,after=b,
                              **match(books,a,b)))
            if code in ("U01C","T01C") and end==FINAL:
                lookup = {t["opened"]:t for t in books["fixed_ticks"].ledger}
                gates = {t["minute"]:t["gate"] for t in books["fixed_ticks"].trace}
                for t in books["m1"].ledger:
                    k = t["opened"]
                    tick = lookup.get(k)
                    repriced.append(dict(code=code,minute=stamp(k),m1_net=round(t["usd"],6),
                                    fixed_ticks_net=round(tick["usd"],6) if tick else None,
                                    m1_exit=t["reason"],fixed_ticks_exit=tick["reason"] if tick else None,
                                    entry_check=gates[stamp(k)]))
            if code not in PRINCIPAL or end!=FINAL:
                continue
            before,after = (books[k] for k in ("instant","delayed"))
            left,right = ({t["minute"]:t for t in field.trace} for field in (before,after))
            require(left.keys()==right.keys()=={stamp(t) for t in plans},"Unmatched quote decision")
            for x in sorted(left):
                p,q = left[x],right[x]
                if (p["decision"]=="opened")!=(q["decision"]=="opened"):
                    def status(t):
                        return t["decision"] if t["decision"]!="expired" else t["gate"]
                    signals_changed.append(dict(code=code,minute=x,side=p["side"],instant=status(p),
                                                delayed=status(q)))
    for file,data in (("replays",result),("matched",deltas),("changed",signals_changed),
                      ("repriced",repriced)):
        save(file,data)


def main():
    summary,common,overlap = archive()
    bars,tape,coverage,_ = history()
    days = [label(r["date"]) for r in coverage]
    original = bars["M1"]
    quotes = [tape[i:j] for d in days for i,j in [np.searchsorted(
              tape["time_msc"],[d*1000,(d+DAY)*1000])]]
    candles,clock = build(original,quotes,days,range(len(days)),days,TICK_START)
    study = engine(candles,FINAL)
    summary.append(indicators(study,"2026 recorded quote period"))
    save("indicators",summary)
    quote = prepare(study)
    observed = original[original["time"]>=TICK_START]
    require(np.array_equal(observed[observed["time"]<EXT_END],overlap) and
            np.array_equal(observed,quote[0]),"Overlapping M1 arrays changed")
    rebuilt = rebuild(observed,tape)
    before = original[(original["time"]>=TICK_START-35*DAY)&(original["time"]<TICK_START)]
    source = np.concatenate([before,rebuilt])
    other = prepare(engine(frames(source,TICK_START),FINAL))
    keys = compare_signals(common,prepare(engine(bars,FINAL)),quote,other,source)
    when = np.array(keys)*1000
    ix = np.searchsorted(tape["time_msc"],when)
    save("first-quotes",[dict(minute=stamp(t),first_ms=int(tape["time_msc"][j]-t*1000),
                              spread=round(float(tape["ask"][j]-tape["bid"][j]),2))
                         for t,j in zip(keys,ix)])
    compare_runs(other,clock,QuoteClock(tape),QuoteClock(FlatSpread(tape)))


if __name__=="__main__":
    main()
