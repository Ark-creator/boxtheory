"""Predefined paired stability measures with the twelve transformations of a draw kept together."""
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_qualitysize import parent,read,save,require,PROTECTED


def combined(first,second):
    rows,by_market,clusters = [],[],[]
    for label,records in (("new",first),("previous",second),("combined",first+second)):
        table = defaultdict(dict)
        for t in records:
            key = t["design"],t["draw"],t["regime"]
            k = t["code"].split("-")[0],t["cost"]
            require(k not in table[key],"Duplicate account")
            table[key][k] = t
        require(len(table)==(1152 if label=="combined" else 576) and
                all(len(r)==24 for r in table.values()),"Pairing failure")
        for design in ("short","long","all"):
            for regime in ["All",*sorted({k[2]for k in table})]:
                subset = {k:r for k,r in table.items() if design in ("all",k[0]) and regime in ("All",k[2])}
                for name in PROTECTED:
                    def scores(model):
                        return {k:min(float(r[model,c]["net"])for c in ("base","stress"))>0 for k,r in subset.items()}
                    a,b = scores(name),scores(parent(name))
                    x,y = [[float(r[name,c]["net"])for r in subset.values()]for c in ("base","stress")]
                    halves = sum(all(min(float(r[name,c]["first_net"]),float(r[name,c]["second_net"]))>0
                              for c in ("base","stress"))for r in subset.values())
                    outcomes = Counter()
                    for key in a:
                        outcomes[key[1]] += int(a[key])-int(b[key])
                    delta = sum(a.values())-sum(b.values())
                    require(sum(outcomes.values())==delta,"Pairing mismatch")
                    result = dict(batch=label,design=design,regime=regime,model=name,runs=len(subset),
                        positive=sum(v>0 for v in x),high_positive=sum(v>0 for v in y),
                        both_costs=sum(a.values()),halves_both_costs=halves,delta=delta,
                        gained=sum(a[k] and not b[k]for k in a),lost=sum(b[k] and not a[k]for k in a),
                        median=round(median(x),6),high_median=round(median(y),6),
                        worst_dd=max(float(r[name,c]["dd_pct"])for r in subset.values()for c in ("base","stress")),
                        worst_net=min(x+y),max_flat=max(float(r[name,c]["peak_flat"])for r in subset.values()for c in ("base","stress")),
                        draws_ahead=sum(n>0 for n in outcomes.values()),draws_behind=sum(n<0 for n in outcomes.values()),
                        low_excluding_one=delta-max(outcomes.values()),high_excluding_one=delta-min(outcomes.values()))
                    if regime=="All":
                        rows.append(result)
                    else:
                        by_market.append(result)
                    if label!="combined" and design!="all" and regime=="All":
                        clusters.extend(dict(batch=label,design=design,draw=i,model=name,change_vs_parent=n)
                                        for i,n in sorted(outcomes.items()))
    return rows,by_market,clusters


def main():
    rows,markets,groups = combined(read("results"),read("previous-results"))
    for t in read("matched-costs"):
        r, = [row for row in rows if row["batch"]=="new" and row["design"]==t["design"] and row["model"]==t["model"]]
        for k in ("both_costs","halves_both_costs","median","high_median","worst_dd","max_flat"):
            require(float(t[k])==r[k],"Different primary results")
    for t in read("previous-summary"):
        r, = [row for row in (rows if t["regime"]=="All" else markets) if row["batch"]=="previous"
                 and row["design"]==t["design"] and row["model"]+"-P35"==t["code"] and row["regime"]==t["regime"]]
        prefix = "high_" if t["cost"]=="stress" else ""
        for k in ("positive","median"):
            require(float(t[k])==r[prefix+k],"Recheck summary mismatch")
    save("stability",rows)
    save("conditions",markets)
    save("draw-groups",groups)
    print("Matched categories",len(rows),len(markets),len(groups))


if __name__=="__main__":
    main()
