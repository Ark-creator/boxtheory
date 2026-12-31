"""Independent July restarts with randomized permission to exceed 4x."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18turn import Book,ADAPT,EPS,RAISE,chosen,enrich,read,save,run,require
from m1_u04blend_history import periods,sim,np


class RandomBook(Book):
    def __init__(self,*args,lottery,rate,**opts):
        self.lottery,self.rate = lottery,rate
        super().__init__(*args,**opts)

    def decision(self,minute,side,cost,basis,peak):
        cap,label = super().decision(minute,side,cost,basis,peak)
        if label=="protect" or self.info[minute].atr+EPS<self.rule.minimum*cost:
            return cap,label
        return (self.limit,"random") if self.lottery[minute]<self.rate else (4.,"normal")


def calibration():
    pool = [t for t in read("trades") if t["code"]=="C04-P35" and t["phase"] in ("older","early")
            and t["pattern"]!="protect"]
    rates = {}
    rule = chosen()
    for c,opts in sim.COSTS.items():
        cost = opts["spread"]+.27*opts.get("cost",1)
        g = [t for t in pool if t["cost"]==c and float(t["entry_atr"])+EPS>=rule.minimum*cost]
        n = sum(t["pattern"] in RAISE for t in g)
        require(0<n<len(g) and all(t["opened"]<"2026-07-01"for t in g),"Invalid calibration")
        rates[c] = dict(qualified=len(g),selected=n,rate=n/len(g))
    return rates


def schedule(data,seed):
    # Assign each minute its own draw in time order, even if it has no order.
    u = np.random.default_rng(seed).random(len(data[0]))
    return {int(data[0]["time"][k]):u[k] for k in data[1]["U04"][1]}


def batch(part):
    sim.init()
    _,raw,a,z = next(q for q in periods()if q[0]=="late")
    data = enrich(raw)
    rates = calibration()
    hist = {(r["code"],r["cost"]):r for r in read("history") if r["phase"]=="late"}
    out = []
    for i in range(part,100,4):
        seed = 331000+i
        lottery = schedule(data,seed)
        for c,opts in sim.COSTS.items():
            for model in ADAPT:
                code = model+"-P35"
                if i==0:
                    for k,extra in ((code,{}),("C04-P35",dict(book_type=RandomBook,lottery=lottery,rate=0.))):
                        ref,_ = run(*data,code,a,z,**extra,**opts)
                        require(all(ref[field]==float(hist[k,c][field]) for field in ("net","dd_pct","trades","above_four")),
                                "Control changed")
                row,_ = run(*data,code,a,z,book_type=RandomBook,lottery=lottery,
                            rate=rates[c]["rate"],**opts)
                out.append(dict(seed=seed,cost=c,**rates[c],**row))
    return out


def summarize(rows):
    out = []
    for r in read("history"):
        if r["phase"]!="late" or r["model"] not in ADAPT:
            continue
        g = [s for s in rows if (s["cost"],s["code"])==(r["cost"],r["code"])]
        require(sorted(s["seed"]for s in g)==list(range(331000,331100)),"Schedules")
        x = [s["net"]for s in g]
        actual = float(r["net"])
        t = dict(code=r["code"],cost=r["cost"],runs=len(g),actual=actual,median=round(median(x),6),
                 actual_ahead=sum(actual>y for y in x),worst=min(x),best=max(x),rate=g[0]["rate"],
                 qualified=g[0]["qualified"],selected=g[0]["selected"])
        for k in ("trades","boosted","above_four","dd_pct"):
            t["actual_"+k] = r[k]
            t["median_"+k] = round(median(s[k] for s in g),6)
        out.append(t)
    return out


if __name__=="__main__":
    with ProcessPoolExecutor(4) as pool:
        rows = [x for g in pool.map(batch,range(4))for x in g]
    save("random",sorted(rows,key=lambda r:(r["seed"],r["cost"],r["code"])))
    table = summarize(rows)
    save("timing",table)
    for row in table:
        print(row["code"],row["cost"],row["actual"],row["median"],row["actual_ahead"])
