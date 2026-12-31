"""Sensitivity of J18 and capped U04 to the account opening date."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend_history import periods,stamp,sim,run,np,DAY,read,save,require


def repeat(phase):
    _,data,a,z = next(r for r in periods()if r[0]==phase)
    days = [d for d in np.unique(data[0]["time"]//DAY).tolist() if a<=d*DAY<z]
    rows = []
    for i,(left,right) in enumerate(zip(days,days[41:])):
        for cost,opts in sim.COSTS.items():
            for code in ("J12D1-P35","J18-P35"):
                r,_ = run(*data,code,left*DAY,(right+1)*DAY,**opts)
                require(r["sessions"]==42 and r["peak_gross"]<=4.000001,"Rolling risk")
                rows.append(dict(phase=phase,start=stamp(left*DAY)[:10],last=stamp(right*DAY)[:10],
                                 cost=cost,disjoint=i%42==0,**r))
    return rows


def summarize(rows):
    original = {(t["phase"],t["start"],t["cost"]):t for t in read("windows") if t["code"]=="J12-P35"}
    require(len(rows)==752 and len(original)==376,"Missing dates")
    table = []
    for phase in ("older","early","late"):
        for cost in sim.COSTS:
            block = [t for t in rows if t["phase"]==phase and t["cost"]==cost]
            a,b = block[::2],block[1::2]
            require(len(a)==len(b)==dict(older=39,early=65,late=84)[phase],"Window count")
            for x,y in zip(a,b):
                t = original[phase,x["start"],cost]
                require(x["model"]=="J12D1" and y["model"]=="J18" and
                        x["start"]==y["start"] and x["last"]==y["last"]==t["last"] and
                        str(x["disjoint"])==str(y["disjoint"])==t["disjoint"],"Calendar")
            for g in (a,b):
                net = [t["net"]for t in g]
                separate = [t["net"] for t in g if t["disjoint"]]
                table.append(dict(phase=phase,cost=cost,model=g[0]["model"],runs=len(g),
                         profitable=sum(x>0 for x in net),median=round(median(net),6),
                         worst=min(net),best=max(net),max_dd=max(t["dd_pct"]for t in g),
                         separate=len(separate),separate_wins=sum(x>0 for x in separate),
                         better_than_cap=sum(x["net"]>y["net"]for x,y in zip(g,a)),
                         smaller_dd_than_cap=sum(x["dd_pct"]<y["dd_pct"]for x,y in zip(g,a)),
                         both_vs_cap=sum(x["net"]>y["net"] and x["dd_pct"]<y["dd_pct"] for x,y in zip(g,a))))
    save("exits-windows",rows)
    save("exits-window-summary",table)


if __name__=="__main__":
    with ProcessPoolExecutor(3,initializer=sim.init)as pool:
        summarize([row for group in pool.map(repeat,("older","early","late"))for row in group])
