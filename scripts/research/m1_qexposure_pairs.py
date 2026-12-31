"""Paired profit, downside and activity on restarts and both price samples."""
from pathlib import Path
import sys
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_qexposure import read,save,require,BENCH,PROTECTED
from m1_qexposure_effects import PAIRS


def compare(archive,rows):
    sample = {model:{} for model in PROTECTED}
    for t in rows:
        key = (t["start"],) if archive=="historical" else (t["draw"],t["regime"])
        group = sample[t["code"].split("-")[0]].setdefault(key,{})
        require(t["cost"] not in group,"Duplicate account")
        group[t["cost"]] = t
    n = dict(historical=84,new=576,previous=576,combined=1152)[archive]
    for family in BENCH:
        for a,b in PAIRS:
            x,y = sample[family+a],sample[family+b]
            require(len(x)==n and x.keys()==y.keys(),"Matched periods")
            def net(g,i,c):
                return float(g[i][c]["net"])
            def won(g):
                return {i for i in g if min(net(g,i,c) for c in ("base","stress"))>0}
            w1,w2 = won(x),won(y)
            beat = {i for i in x if all(net(x,i,c)>net(y,i,c)for c in ("base","stress"))}
            for c in ("base","stress"):
                diff = [net(x,i,c)-net(y,i,c) for i in x]
                dd = [float(x[i][c]["dd_pct"])-float(y[i][c]["dd_pct"])for i in x]
                activity = [int(x[i][c]["trades"])-int(y[i][c]["trades"])for i in x]
                lower_loss = sum(net(y,i,c)<net(x,i,c)<=0 for i in x)
                ahead = sum(v>0 for v in diff)
                yield dict(sample=archive,cost=c,model=family+a,against=family+b,runs=n,
                    higher_net=ahead,smaller_loss=lower_loss,profitable_and_higher=ahead-lower_loss,
                    lower_dd=sum(d<0 for d in dd),higher_and_lower_dd=sum(v>0 and d<0 for v,d in zip(diff,dd)),
                    median_delta=round(median(diff),6),median_drawdown_delta=round(median(dd),6),
                    median_trade_change=median(activity),both_costs=len(w1),reference_both_costs=len(w2),
                    gained=len(w1-w2),lost=len(w2-w1),both_positive=len(w1&w2),higher_at_both=len(beat),positive_and_higher_both=len(beat&w1))


if __name__=="__main__":
    new,old = read("results"),read("previous-results")
    rows = [r for label,data in (("historical",read("windows")),("new",new),("previous",old),
                                ("combined",new+old))for r in compare(label,data)]
    require(len(rows)==144,"Missing pairs")
    for t in read("stability"):
        if t["design"]!="all":
            continue
        for r in rows:
            if (r["sample"],r["model"])==(t["batch"],t["model"]):
                require(r["both_costs"]==int(t["both_costs"]),"Disagree on costs")
    save("comparisons",rows)
