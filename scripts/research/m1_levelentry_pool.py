"""Pair the two disjoint sets of price sequences for the fixed midday follow-up."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_levelentry_hours import MODELS, save
from m1_levelentry import read, require


def pool():
    first = read("prices")
    second = read("hours/confirm-prices")
    require(len({p["sha256"] for p in first+second})==1152 and
            len({p["dates"] for p in first+second})==96,"Repeated prices or sequences")
    raw = read("results")+read("hours/results")+read("hours/confirm-results")
    rows = {}
    for t in raw:
        key = (t["model"],t.get("skip","none"),t["cost"],t["sha256"])
        if key[0] not in MODELS or key[1] not in ("none","12-15"):
            continue
        require(key not in rows, "Duplicate account")
        rows[key] = {k:float(t[k]) for k in ("net","first_net","second_net","peak_flat","dd_pct","trades")}
    require(len(rows)==1152*4*2,"Account coverage")
    out = []
    for regime in ["All",*sorted({r["regime"] for r in first})]:
        paths = [t["sha256"] for t in first+second if regime in ("All",t["regime"])]
        for name in MODELS:
            for skip in ("none","12-15"):
                a,b = [[rows[name,skip,c,p] for p in paths] for c in ("base","stress")]
                out.append(dict(model=name,skip=skip,regime=regime,paths=len(a),
                    positive=sum(t["net"]>0 for t in a),high_positive=sum(t["net"]>0 for t in b),
                    both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                    halves_both_costs=sum(min(t[k] for t in pair for k in ("first_net","second_net"))>0
                                          for pair in zip(a,b)),
                    median=round(median(t["net"] for t in a),6),
                    high_median=round(median(t["net"] for t in b),6),
                    min_net=min(t["net"] for t in a+b),max_net=max(t["net"] for t in a+b),
                    median_trades=median(t["trades"] for t in a),
                    max_flat=max(t["peak_flat"] for t in a+b),
                    worst_dd=max(t["dd_pct"] for t in a+b),
                    beats_original_both=sum(all(rows[name,skip,c,p]["net"]>rows[name,"none",c,p]["net"]
                                                for c in ("base","stress")) for p in paths)))
    save("pooled",out)


if __name__=="__main__":
    pool()
