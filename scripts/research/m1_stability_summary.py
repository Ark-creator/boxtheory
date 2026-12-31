"""Reconcile matched tests and distinguish absolute profits from improvements."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_stability import read,save,parent,panel,CODES,BASE,require,focus

COUNTS = dict(one=210,two=189,older=39,costs=189,sim21=256,sim42=256,harsh42=256,
              jitter=64,extra=64,omit=15)


def stats(test,code,group,ref):
    require(group.keys()==ref.keys() and len(group)==COUNTS[test],"Unmatched samples")
    net = [float(t["net"]) for t in group.values()]
    dd = [float(t["dd_pct"]) for t in group.values()]
    changes = [round(float(t["net"])-float(ref[k]["net"]),6) for k,t in group.items()]
    drops = [round(float(ref[k]["dd_pct"])-float(t["dd_pct"]),6) for k,t in group.items()]
    return dict(code=code,parent=parent(code),test=test,runs=len(group),
                profitable=sum(x>0 for x in net),flat=net.count(0.),median=round(median(net),6),
                worst=min(net),best=max(net),max_dd=max(dd),median_dd=round(median(dd),6),
                joint=sum(x>0 and y>0 for x,y in zip(changes,drops)),
                ahead=sum(x>0 for x in changes),lower_dd=sum(x>0 for x in drops),
                median_delta=round(median(changes),6),median_dd_drop=round(median(drops),6),
                touched=sum(int(x["first_hit_day"])>0 for x in group.values()),
                finished=sum(x>=3000 for x in net),median_trades=median(int(t["trades"]) for t in group.values()))


def main():
    parts = defaultdict(dict)
    for name,key in (("windows","start"),("scenarios","path"),("timing","sample")):
        for row in read(name):
            if name=="scenarios":
                if row["cost"]=="stress" and row["sessions"]=="21":
                    continue
                test = "sim"+row["sessions"] if row["cost"]=="base" else "harsh42"
            else:
                test = row["test"]
            group = parts[test,row["code"]]
            require(row[key] not in group,"Duplicate paired row")
            group[row[key]] = row
    table = [stats(test,c,parts[test,c],parts[test,parent(c)]) for c in panel() for test in COUNTS]
    save("summary",table)
    checks = {(t["test"],t["code"]):t for t in table}
    history = {(r["phase"],r["code"]):r for r in read("history")}
    quotes = {(r["phase"],r["code"]):r for r in read("quotes")}
    require(len(history)==5*len(CODES) and len(quotes)==6*len(CODES),"Sample count")
    out = []
    for c in CODES[len(BASE):]:
        row = dict(code=c,parent=parent(c),development_pick=c in focus())
        for phase in ("older","early","late","base","stress"):
            case,ref = history[phase,c],history[phase,parent(c)]
            gain = round(float(case["net"])-float(ref["net"]),6)
            drop = round(float(ref["dd_pct"])-float(case["dd_pct"]),6)
            row.update({phase+"_delta":gain,phase+"_dd_drop":drop,phase+"_joint":gain>0 and drop>0})
        row["stress_positive"] = float(history["stress",c]["net"])>0
        row["fixed_positive"] = all(float(quotes[n,c]["net"])>0 for n in ("fast","main","slow"))
        if c in panel():
            row["median_positive"] = checks["jitter",c]["median"]>0
            row["both_majority"] = all(checks[h,c]["profitable"]>COUNTS[h]/2 for h in ("sim42","harsh42"))
        else:
            row.update(median_positive=None,both_majority=None)
        row["passed"] = all(row[k] for k in ("older_joint","late_joint","base_joint","stress_positive",
                                               "fixed_positive","median_positive","both_majority"))
        out.append(row)
    save("gates",out)
    print("Passed", [t["code"] for t in out if t["passed"]])


if __name__=="__main__":
    main()
