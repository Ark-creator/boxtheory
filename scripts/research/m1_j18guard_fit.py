"""Rank J18 guard settings on earlier MT5 candles and freeze the first candidate."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from concurrent.futures import ProcessPoolExecutor
from m1_j18guard import DAY,DOC,BENCH,RULES,save,read,run,stamp,require,j
from m1_u04blend_fit import inputs,sim,np


def evaluate(phase):
    sim.init()
    _,data,a,z = next(g for g in inputs() if g[0]==phase)
    days = [int(t)*DAY for t in np.unique(data[0]["time"]//DAY) if a<=int(t)*DAY<z]
    require(len(days)==(80 if phase=="older" else 106),"Calendar")
    sections = [days]+[days[i:i+20] if i+40<=len(days) else days[i:] for i in range(0,len(days)-19,20)]
    require(sum(sections[1:],[])==days,"Non-overlapping blocks")
    rows = []
    for i,chunk in enumerate(sections):
        for model in (*BENCH,*RULES):
            for cost,opts in sim.COSTS.items():
                r,_ = run(*data,model+"-P35",chunk[0],chunk[-1]+DAY,**opts)
                require(r["sessions"]==len(chunk),"Missing sessions")
                rows.append(dict(phase=phase,block=i,cost=cost,start=stamp(chunk[0])[:10],
                                 last=stamp(chunk[-1])[:10],**r))
    return rows


def rank(rows):
    index = {(r["model"],r["phase"],r["block"],r["cost"]):r for r in rows}
    require(len(index)==len(rows)==330,"Training coverage")
    ref = index["J18","early",0,"base"]["net"]
    table = []
    for name,rule in RULES.items():
        whole = [r for r in rows if r["block"]==0 and r["model"]==name]
        count = min(r["trades"] for r in whole if r["cost"]=="base")
        dd = max(r["dd_pct"] for r in whole)
        early = index[name,"early",0,"base"]["net"]
        eligible = count>=40 and dd<=10 and early>=.8*ref
        paired = [min(index[name,phase,i,c]["net"] for c in sim.COSTS) for phase,n in
                 (("older",4),("early",5))for i in range(1,n+1)]
        table.append(dict(model=name,**vars(rule),eligible=eligible,early_net=early,
                     early_pct_of_j18=round(100*early/ref,4),min_trades=count,worst_dd=dd,
                     green_both=sum(v>0 for v in paired),tail=round(sum(sorted(paired)[:2])/2,6),
                     total=round(sum(r["net"] for r in whole),6)))
    table.sort(key=lambda t:(not t["eligible"],-t["green_both"],-t["tail"],-t["total"],t["model"]))
    for i,t in enumerate(table):
        t["selected"] = i==0
    return table


if __name__=="__main__":
    with ProcessPoolExecutor(2)as pool:
        rows = [r for g in pool.map(evaluate,("older","early"))for r in g]
    for t in j.read("exits-history"):
        if t["phase"] in ("older","early") and t["model"] in BENCH:
            ref, = [r for r in rows if r["phase"]==t["phase"] and r["model"]==t["model"]
                    and not r["block"] and r["cost"]=="base"]
            require(all(float(t[k])==ref[k]for k in ("net","dd_pct","trades")),"Changed control")
    table = rank(rows)
    if (DOC/"selection.csv").exists():
        require(read("selection")==[{k:str(v)for k,v in r.items()} for r in table],"Selection changed")
    save("development",rows)
    save("selection",table)
    print(table[0])
