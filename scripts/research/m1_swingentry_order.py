"""Post-selection checks for source-day order and repetition. No parameter changes."""
from itertools import permutations
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_swingentry_quotes as q
from m1_swingentry import require,chosen,read,save,prepare,run,DAY

SEED = 2026122732


def layouts(days):
    require(len(days)==15 and all((t-days[0])//DAY%7==[0,3,4,5,6][i%5]
                                     for i,t in enumerate(days)),"Quote calendar")
    seen = set()
    for i,weeks in enumerate(permutations(range(3))):
        order = tuple(k*5+j for k in weeks for j in range(5))
        seen.add(order)
        yield "actual" if i==0 else "five_day",i,order,days,q.TICK_START,q.FINAL
    rng = np.random.default_rng(SEED)
    for i in range(48):
        while True:
            idx = np.array([rng.permutation(3) for j in range(5)]).T*5+np.arange(5)
            order = tuple(idx.ravel().tolist())
            if order not in seen:
                break
        seen.add(order)
        yield "once",i,order,days,q.TICK_START,q.FINAL
    for i in range(3):
        k = 5*i
        picks = []
        for t in q.SESSIONS:
            while (days[k%15]-t)%(7*DAY):
                k += 1
            picks.append(k%15)
            k += 1
        yield "cycle",i,tuple(picks),q.SESSIONS,q.FINAL,q.END


def main():
    raw = q.source()
    rows = []
    refs = {t["code"]:t for t in read("quotes/fixed") if t["scenario"]=="main"}
    for label,n,picks,days,warm,end in layouts(raw[2]):
        require(all((raw[2][k]-day)%(7*DAY)==0 for day,k in zip(days,picks,strict=True)) and
                (label=="cycle" or sorted(picks)==list(range(15))),"Day mismatch")
        candles,clock = q.build(*raw,picks,days,warm)
        data = prepare(q.engine(candles,end))
        for mode in ("main","jitter"):
            opts = q.settings("main")
            if mode=="jitter":
                opts["schedule"] = q.timing(SEED+n,data[0]["time"])
            for model in ("H01","H01D2",chosen()):
                code = model+"-P35"
                row,b = run(*data,code,days[0],end,clock=clock,**opts)
                require(row["sessions"]==len(days) and abs(sum(x["usd"]for x in b.ledger)-row["net"])<1e-5,
                        "Order replay")
                if label=="actual" and mode=="main":
                    require(all(float(refs[code][key])==row[key] for key in ("net","dd_pct","trades")),
                            "Original order mismatch")
                rows.append(dict(group=label,sample=n,scenario=mode,source_indices=" ".join(map(str,picks)),**row))
    require(len(rows)==342,"Missing replay")
    save("order",rows)
    table = []
    for label in ("actual","five_day","once","cycle"):
        for mode in ("main","jitter"):
            for model in ("H01","H01D2",chosen()):
                g = [t for t in rows if (t["group"],t["scenario"],t["model"])==(label,mode,model)]
                net = [t["net"] for t in g]
                table.append(dict(group=label,scenario=mode,model=model,sessions=g[0]["sessions"],
                           runs=len(g),positive=sum(v>0 for v in net),inactive=sum(t["trades"]==0 for t in g),
                           negative=sum(v<0 for v in net),median=round(median(net),6),
                           worst=min(net),best=max(net),max_dd=max(t["dd_pct"] for t in g),
                           median_trades=median(t["trades"] for t in g)))
    save("order-summary",table)
    print(len(rows),"order checks")


if __name__=="__main__":
    main()
