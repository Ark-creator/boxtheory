"""Exploratory comparison to separate the cap from entry and exit changes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04adaptive_markets import (FIRST,REGIMES,N,paths,sim,market,END,engine,prepare,
    require,chosen,run,read,save,Guarded,ProcessPoolExecutor,summarize)
from m1_t01a_control import U04Capped


def worker(job):
    rep,k,choice = job
    src = sim.SOURCE
    m,_ = market(src,src.draw(rep),rep,k)
    digest = sim.fingerprint(m)
    data = prepare(engine(src.frames(m),END))
    results = []
    for cost in sim.COSTS:
        for name in ("U04",choice+"D3",choice+"D6"):
            cap_only = name=="U04"
            opts = dict(book_type=U04Capped) if cap_only else dict(runner=run,model=name,book_type=Guarded)
            row,_,_ = paths.replay(data,"P35",cost,**opts)
            require(row["gross_max"]<=6.000001,"Gross cap")
            results.append(dict(path=(rep-FIRST)*12+k+1,draw=rep,regime=REGIMES[k],
                code="U04x6-P35" if cap_only else name+"-P35",sha256=digest,
                gold_pct=round(100*(float(m["close"][-1])/src.last-1),6),**row))
    return results


def main():
    choice = chosen()
    jobs = [(i,k,choice) for i in range(FIRST,FIRST+N) for k in range(len(REGIMES))]
    out = []
    with ProcessPoolExecutor(7,initializer=sim.init)as pool:
        for i,group in enumerate(pool.map(worker,jobs),1):
            out.extend(group)
            if i%192==0:
                print(i,flush=True)
    save("diagnostic",out)


def check():
    hashes = {r["path"]:r["sha256"] for r in read("draws")}
    results = read("diagnostic")
    require(len(hashes)==768 and len(results)==768*6 and
            all(hashes[r["path"]]==r["sha256"] for r in results),"Matched prices")
    tab = []
    for c in sorted({r["code"] for r in results}):
        for cost in sim.COSTS:
            g = [{k:float(t[k]) for k in ("net","first_net","second_net","peak_flat","dd_pct","trades",
                 "first_hit_day","worst_ticket_pct","stopout","gap_stops","gold_pct","balance","buy_net","sell_net",
                 "losses_over4")} for t in results if t["cost"]==cost and t["code"]==c]
            tab.append(dict(code=c,**summarize(g,"All","P35",cost)))
    save("diagnostic-summary",tab)


if __name__=="__main__":
    if "--check" in sys.argv:
        check()
    else:
        main()
