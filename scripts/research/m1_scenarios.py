"""Run paired, offline scenario tests with the established S06 and P12 books."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import os

sys.path.insert(0,str(Path(__file__).resolve().parent))
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from m1_scenarios_market import (Source, prices, fingerprint, PRICES, REGIMES, REPS,
                                  DAY, START, DAYS, LENGTH, require, pace)

DOC = pace.ROOT/"docs/research/m1-scenarios-mt5-2026-12-27"
CODES = ("S06","P12")
COSTS = {"base":dict(spread=.22), "stress":dict(spread=.32,cost=2)}
GOAL = 4000
HORIZONS = (21,42)
SOURCE = None


def prepare(bars,end,n):
    st = pace.engine(bars,end)
    require(len(st.f.i)==n*600,"Missing M1 decisions")
    opt = {"L21":pace.s.old.inputs(st)[0]["L21"]}
    c,base,hot,strong,atr = pace.s.features(st,opt)["L21"]
    return st.f.m,{code:((c,pace.S06,hot,strong,atr),base) for code in CODES}


def account(ledger,days):
    events,pnl,pay = Counter(),Counter(),Counter()
    for t in ledger:
        events[t["opened"]] += 1
        events[t["closed"]] -= 1
        pnl[t["closed"]] += t["usd"]
        pay[t["closed"]//DAY] += t["usd"]
    cash,active,high,first = 1000.,0,1000.,0
    for minute in sorted(events):
        active += events[minute]
        cash += pnl[minute]
        require(active>=0, "Negative position count")
        if active==0:
            high = max(high,cash)
            if high>=GOAL and not first:
                first = 1+list(days).index(minute//DAY)
    curve = 1000.+np.cumsum([pay[int(d)] for d in days])
    require(not active and abs(curve[-1]-cash)<1e-5 and high>=max(curve)-1e-6,"Settlement")
    return curve,high,first


def run(m,data,code,days,cost):
    start,end = int(days[0]*DAY),int((days[-1]+1)*DAY)
    r,b = pace.replay(m,data,code,start,end,**COSTS[cost])
    curve,high,first = account(b.ledger,days)
    peak,low = b.drawdown_pair
    require(r["days"]==len(days) and abs(b.balance-curve[-1])<1e-5 and b.leverage==500 and
            b.initial==1000 and abs((peak-low)*100/peak-r["equity_drawdown_pct"])<1e-5 and
            b.closed_peak>=high-1e-6 and
            max(Counter(t["opened"]//DAY for t in b.ledger).values(),default=0)<=10,"Replay audit")
    row = dict(code=code,cost=cost,sessions=len(days),balance=r["balance"],peak_flat=round(high,6),
               peak_closed=round(b.closed_peak,6),dd_pct=r["equity_drawdown_pct"],trades=r["closed"],
               net=r["net_usd"],hit_flat=bool(first),first_hit_day=first,finished=b.balance>=GOAL,
               buys=r["buy"]["n"],sells=r["sell"]["n"],worst_day=r["worst_day_usd"],
               worst_trade_pct=round(min((t["realized_pct"] for t in b.ledger),default=0),6),
               max_planned_pct=r["max_stop_budget_pct"],max_open=b.peak_open,
               over_budget=sum(-t["realized_pct"]>t["tier"]+1e-7 for t in b.ledger))
    return row,curve


def path(source,draw,rep,regime):
    mid = REGIMES.index(regime)*REPS+rep+1
    m = prices(source,draw,rep,regime)
    bars = source.frames(m)
    all_m,data = prepare(bars,int((DAYS[-1]+1)*DAY),42)
    end = int(DAYS[21]*DAY)
    if rep==0:
        short,plans = prepare(bars,end,21)
        for code in CODES:
            args,stream = data[code]
            require({i:v for i,v in stream.items() if i<len(short)}==plans[code][1] and
                    all({i for i in args[j] if i<end}==plans[code][0][j] for j in (2,3)),
                    "Look ahead")
    rows,series = [],{}
    closes = m["close"][np.r_[draw[4][1:],len(m)]-1]/source.last*100.
    for cost in COSTS:
        for code in CODES:
            for n in HORIZONS:
                row,curve = run(all_m,data,code,DAYS[:n],cost)
                if n==21:
                    prefix = curve
                    if rep==0:
                        require(run(short,plans,code,DAYS[:21],cost)[0]==row,"Prefix changed")
                else:
                    require(np.array_equal(curve[:21],prefix),"Ledger changed")
                    series[code+"_"+cost] = curve.round(6).tolist()
                rows.append(dict(regime=regime,path=mid,replicate=rep,
                                 gold_pct=round(closes[n-1]-100,6),**row))
    daily = [dict(path=mid,session=i+1,gold=round(float(g),6),
                  **{k:v[i] for k,v in series.items()}) for i,g in enumerate(closes)]
    info = dict(path=mid,regime=regime,replicate=rep,minutes=len(m),sha256=fingerprint(m),
                blocks=" ".join(map(str,draw[5][::5])))
    return rows,daily,info


def init():
    global SOURCE
    SOURCE = Source()


def worker(rep):
    draw = SOURCE.draw(rep)
    return [path(SOURCE,draw,rep,regime) for regime in REGIMES]


def controls():
    src = Source()
    m,data = prepare(src.bars,START,231)
    days = np.unique(m["time"]//DAY)
    controls = []
    for ref in pace.read("summary",pace.DOC):
        code = ref["code"]
        if code in CODES:
            r,_ = run(m,data,code,days,"base")
            require(abs(r["net"]-float(ref["base_net"]))<1e-5 and
                    r["trades"]==int(ref["trades"]) and abs(r["dd_pct"]-float(ref["dd_pct"]))<1e-6,
                    "Historical reference mismatch")
            controls.append(dict(test="original",**r))
    require(len(controls)==2,"Missing controls")
    flat = src.draw(0)[0].copy()
    for key in PRICES:
        flat[key] = src.last
    z,plans = prepare(src.frames(flat),int((DAYS[-1]+1)*DAY),42)
    for code in CODES:
        r,_ = run(z,plans,code,DAYS,"base")
        require(r["balance"]==1000 and r["trades"]==0 and r["dd_pct"]==0,"Flat control")
        controls.append(dict(test="flat",**r))
    return controls


def main(workers):
    checks = controls()
    pace.save("checks",checks,DOC)
    print("Historical and motionless controls passed",flush=True)
    rows,daily,manifest = [],[],[]
    with ProcessPoolExecutor(max_workers=workers,initializer=init) as pool:
        for i,part in enumerate(pool.map(worker,range(REPS)),1):
            for r,d,m in part:
                rows.extend(r)
                daily.extend(d)
                manifest.append(m)
            if i%4==0:
                print("Finished",i*len(REGIMES),"markets",flush=True)
    count = REPS*len(REGIMES)
    require(len(set(t["sha256"] for t in manifest))==count and
            len(rows)==count*8 and len(daily)==count*42,"Missing or duplicate paths")
    for name,group in (("paths",rows),("daily",daily),("draws",manifest)):
        pace.save(name,sorted(group,key=lambda t:t["path"]),DOC)


if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers",type=int,default=8)
    main(ap.parse_args().workers)
