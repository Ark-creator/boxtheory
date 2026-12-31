"""Frozen MT5 controls, alternative order rules, account restarts and spread sensitivity."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_u04select_guard as prior
from m1_directional import (panel, read, save, run, require, stamp, DOC, BENCH, DAY, prepare)
from m1_qexposure_history import (sim, engine, past, early, fills, np, EXT_START, JULY, EXT_END)

CODES = panel()
CHECKS = ("trades","net","dd_pct","peak_gross","peak_risk","peak_book","peak_flat","trail_updates")


def full():
    return prepare(engine(sim.SOURCE.bars,EXT_END))


def periods():
    yield "older",prepare(past.history(np.load(past.CACHE,allow_pickle=False))[0]),past.START,past.END
    yield "early",prepare(engine(early(),JULY)),EXT_START,JULY
    data = full()
    yield "late",data,JULY,EXT_END
    yield "base",data,EXT_START,EXT_END


def controls(name, key):
    return {(r[key],r["cost"],r["model"]):r for r in prior.read(name) if r["model"] in BENCH}


def verify(refs, key, cost, r):
    if r["model"] in BENCH:
        ref = refs.pop((key, cost, r["model"]))
        require(all(abs(r[k]-float(ref[k]))<1.e-6 for k in CHECKS), "Control changed")


def history():
    sim.init()
    refs = controls("history","phase")
    partial, rows, trades, stops = {}, [], [], []
    for phase,data,a,z in periods():
        for cost,opts in sim.COSTS.items():
            for code in CODES:
                r,b = run(*data,code,a,z,**opts)
                require(r["sessions"]==dict(older=80,early=106,late=125,base=231)[phase],"Coverage")
                verify(refs, phase, cost, r)
                rows.append(dict(phase=phase,cost=cost,**r))
                trades.extend(fills(code,b,cost,phase))
                if phase=="early":
                    partial[code,cost] = b.ledger
                if phase=="base":
                    require(partial[code,cost]==[t for t in b.ledger if t["opened"]<JULY],
                            "Early decisions changed with subsequent data")
                    stops.extend(dict(code=code,cost=cost,**t) for t in b.moves)
    require(not refs and len(rows)==8*len(CODES), "Missing historical accounts")
    save("history",rows)
    save("trades",trades)
    save("stops",stops)
    print("Verified all prior midday controls and first-period trades",flush=True)


def window_part(codes):
    sim.init()
    data = full()
    days = [int(d)*DAY for d in np.unique(data[0]["time"]//DAY) if JULY<=d*DAY<EXT_END]
    windows = []
    for i,(left,right) in enumerate(zip(days,days[41:])):
        for code in codes:
            for cost,opts in sim.COSTS.items():
                r,b = run(*data,code,left,right+DAY,**opts)
                first = round(sum(t["usd"] for t in b.ledger if t["closed"]<days[i+21]),6)
                require(r["sessions"]==42, "Restart length")
                windows.append(dict(start=stamp(left)[:10], last=stamp(right)[:10],
                                    cost=cost, disjoint=i%42==0, first_net=first,
                                    second_net=round(r["net"]-first,6), **r))
    return windows


def windows():
    with ProcessPoolExecutor(4) as pool:
        rows = [r for g in pool.map(window_part, [CODES[i::4] for i in range(4)]) for r in g]
    refs = controls("windows","start")
    for r in rows:
        verify(refs,r["start"],r["cost"],r)
    require(not refs and len(rows)==84*2*len(CODES), "Missing restarts")
    save("windows",rows)
    result = []
    for code in CODES:
        a,b = [[r for r in rows if r["code"]==code and r["cost"]==cost] for cost in ("base","stress")]
        require(len(a)==len(b)==84 and all(x["start"]==y["start"] for x,y in zip(a,b)), "Window pairing")
        result.append(dict(model=a[0]["model"], runs=len(a),
                    positive=sum(t["net"]>0 for t in a), high_positive=sum(t["net"]>0 for t in b),
                    both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                    halves_both_costs=sum(min(t[k] for t in pair for k in ("first_net","second_net"))>0
                                          for pair in zip(a,b)),
                    median_buy_net=round(median(t["buy_net"] for t in a),6),median_sell_net=round(median(t["sell_net"] for t in a),6),
                    median=round(median(t["net"] for t in a),6), high_median=round(median(t["net"] for t in b),6),
                    worst_net=min(t["net"] for t in a+b), best_net=max(t["net"] for t in a+b),
                    worst_dd=max(t["dd_pct"] for t in a+b), max_flat=max(t["peak_flat"] for t in a+b)))
    save("window-summary",result)
    print("Reconciled 84 restarts at both cost levels per account",flush=True)


def spread():
    sim.init()
    data = full()
    rows = []
    refs = {(r["phase"],r["cost"],r["model"]):r for r in read("history")}
    for phase,left in (("base",EXT_START),("late",JULY)):
        for cost,opts in sim.COSTS.items():
            for shift in range(-2,3):
                width = round(opts["spread"]+shift/100,2)
                for code in CODES:
                    r,b = run(*data,code,left,EXT_END,**dict(opts,spread=width))
                    if not shift:
                        ref = refs[phase,cost,r["model"]]
                        require(all(abs(float(ref[f])-r[f])<1.e-6 for f in CHECKS),"Center spread")
                    rows.append(dict(phase=phase, cost=cost, change_cents=shift, spread=width, **r))
    save("spread",rows)
    print("Spread tests complete",flush=True)


if __name__=="__main__":
    DOC.mkdir(exist_ok=True)
    for task in sys.argv[1:] or ("history","windows","spread"):
        {"history":history, "windows":windows, "spread":spread}[task]()
