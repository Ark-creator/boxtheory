"""Separate amplitude from the imposed reversal window on new U04 draws."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04future import (FIRST,N,PROFILES,END,PRICES,REGIMES,validate,np,market,
                         original,engine,sim,save,read,replay,require,ProcessPoolExecutor)
from m1_u04future_results import summarize

CASES = tuple((k,w)for k in (.55,1.45)for w in (0,240,35))


def generate(src,draw,scale,window):
    m = draw[0].copy()
    x = draw[1]*scale
    if window:
        trail = np.r_[0.,np.cumsum(x[3])]
        x[3,window:] -= (trail[window:-1]-trail[:-window-1])/window
    y = np.round(src.last*np.exp(x+np.r_[0.,x[3,:-1].cumsum()]),2)
    m["open"],m["close"] = y[0],y[3]
    m["high"],m["low"] = y.max(axis=0),y.min(axis=0)
    validate(m)
    return m


def worker(job):
    rep,k,w = job
    src = sim.SOURCE
    draw = src.draw(rep)
    m = generate(src,draw,k,w)
    if (k,w) in ((.55,240),(1.45,35)):
        compare = market(src,draw,rep,5 if k==.55 else 6)[0]
        require(np.array_equal(m,compare),"Unmatched transformation")
    data = original.prepare(engine(src.frames(m),END))
    tag = dict(draw=rep,regime=f"{k:.2f}x / "+(f"{w} min" if w else "unfiltered"),
               scale=k,window=w,sha256=sim.fingerprint(m))
    g = round(float(m["close"][-1]/src.last-1)*100,6)
    return [dict(**tag,gold_pct=g,**replay(data,p,c)[0]) for p in PROFILES for c in sim.COSTS]


def main():
    jobs = [(i,k,w)for i in range(FIRST+N,FIRST+2*N)for k,w in CASES]
    rows = []
    with ProcessPoolExecutor(8,initializer=sim.init) as pool:
        for i,part in enumerate(pool.map(worker,jobs),1):
            rows.extend(part)
            if i%96==0:
                print("Follow-up",i,flush=True)
    known = {r["sha256"] for r in read("draws")}
    current = {r["sha256"] for r in rows}
    require(len(current)==len(jobs) and not current.intersection(known),"Duplicate path")
    out = []
    for k,w in CASES:
        for p in PROFILES:
            for c in sim.COSTS:
                g = [r for r in rows if (r["scale"],r["window"],r["profile"],r["cost"])==(k,w,p,c)]
                require(len({r["draw"] for r in g})==N,"Pairing")
                out.append(dict(scale=k,window=w,**summarize(g,g[0]["regime"],p,c)))
    save("followup",rows)
    save("followup-summary",out)
    print(len(rows),"follow-up accounts",sum(t["stopout"] for t in rows),"stop-outs")


if __name__=="__main__":
    main()
