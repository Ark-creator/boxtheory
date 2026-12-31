"""Diagnostic only. Reprice the same candle accounts within two cents of each spread."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18turn import enrich,panel,read,save,run,require
from m1_j18turn_components import SplitBook
from m1_u04blend_history import periods,sim


def evaluate(job):
    phase,cost = job
    sim.init()
    _,raw,a,z = next(p for p in periods()if p[0]==phase)
    data = enrich(raw)
    refs = {t["code"]:t for t in read("history")if (t["phase"],t["cost"])==job}
    alt = {t["code"]:t for t in read("components")if (t["phase"],t["cost"])==job
           and t["guards"]=="both" and t["signals"]=="break"}
    rows = []
    for cent in range(-2,3):
        opts = dict(sim.COSTS[cost])
        opts["spread"] = round(opts["spread"]+cent/100,2)
        for code in panel():
            r,b = run(*data,code,a,z,**opts)
            if cent==0:
                require(all(r[k]==float(refs[code][k]) for k in ("net","dd_pct","trades")),"Anchor changed")
            diag = dict(break_only_net=None,spike_effect=None,spike_count=None,spike_pnl=None)
            if code in alt:
                other,_ = run(*data,code,a,z,book_type=SplitBook,guards="both",signals="break",**opts)
                if cent==0:
                    require(other["net"]==float(alt[code]["net"]),"Ablation changed")
                spikes = [t["usd"] for t in b.ledger if t["pattern"]=="spike"]
                diag = dict(break_only_net=other["net"],spike_effect=round(r["net"]-other["net"],6),
                            spike_count=len(spikes),spike_pnl=round(sum(spikes),6))
            rows.append(dict(phase=phase,cost=cost,change_cents=cent,spread=opts["spread"],code=code,
                        net=r["net"],dd_pct=r["dd_pct"],trades=r["trades"],low=r["low"],**diag))
    return rows


if __name__=="__main__":
    with ProcessPoolExecutor(4) as pool:
        jobs = [(phase,cost)for phase in ("base","late") for cost in sim.COSTS]
        rows = [r for g in pool.map(evaluate,jobs)for r in g]
    require(len(rows)==140,"Sensitivity coverage")
    save("spread",rows)
    print("Reconciled spread tests",len(rows))
