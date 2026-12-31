"""Audit paired scenario CSVs, summarize account risk and compare both sizing rules."""
from statistics import median
from collections import defaultdict
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np

from m1_scenarios import DOC, CODES, HORIZONS, GOAL, COSTS, REPS, REGIMES, pace, require


def summary(rows):
    balances = [float(t["balance"]) for t in rows]
    dd = [float(t["dd_pct"]) for t in rows]
    trades = [int(t["trades"]) for t in rows]
    index = lambda values,fn: rows[values.index(fn(values))]["path"]
    return dict(paths=len(rows),profitable=sum(v>1000 for v in balances),
                losses=sum(v<1000 for v in balances),flat=balances.count(1000.),
                worst=min(balances),p05=round(float(np.quantile(balances,.05)),6),
                median=round(median(balances),6),p95=round(float(np.quantile(balances,.95)),6),
                best=max(balances),median_dd=round(median(dd),6),max_dd=max(dd),
                dd_ge_10=sum(v>=10 for v in dd),dd_ge_20=sum(v>=20 for v in dd),
                finish_below_900=sum(v<900. for v in balances),
                no_trades=trades.count(0),median_trades=median(trades),
                peak_closed=max(float(t["peak_closed"]) for t in rows),
                peak_flat=max(float(t["peak_flat"]) for t in rows),
                touched_flat=sum(t["hit_flat"]=="True" for t in rows),
                doubled=sum(v>=2000 for v in balances),quadrupled=sum(v>=GOAL for v in balances),
                worst_path=index(balances,min),best_path=index(balances,max),dd_path=index(dd,max),
                worst_day=min(float(t["worst_day"]) for t in rows),
                worst_trade_pct=min(float(t["worst_trade_pct"]) for t in rows))


def main():
    raw = pace.read("paths",DOC)
    days = pace.read("daily",DOC)
    manifest = pace.read("draws",DOC)
    curves = {(t["path"],t["session"]):t for t in days}
    total = REPS*len(REGIMES)
    require(len(raw)==8*total and len(days)==len(curves)==42*total and
            len(manifest)==len({t["sha256"] for t in manifest})==total,"Duplicate or missing data")
    groups = defaultdict(list)
    for t in raw:
        mark = curves[t["path"],t["sessions"]]
        end = float(t["balance"])
        require(abs(end-float(mark[t["code"]+"_"+t["cost"]]))<1e-6 and
                abs(end-1000.-float(t["net"]))<1e-6 and
                abs(float(mark["gold"])-100.-float(t["gold_pct"]))<1e-6 and
                int(t["buys"])+int(t["sells"])==int(t["trades"]) and
                float(t["peak_closed"])>=float(t["peak_flat"])-1e-6 and
                (float(t["peak_flat"])>=GOAL)==(t["hit_flat"]=="True") and
                (end>=GOAL)==(t["finished"]=="True") and
                float(t["max_planned_pct"])<=2.000001,"Account audit failed")
        for regime in (t["regime"],"All"):
            groups[regime,t["cost"],int(t["sessions"]),t["code"]].append(t)
    summaries,pairs = [],[]
    for regime in ("All",*REGIMES):
        for cost in COSTS:
            for n in HORIZONS:
                key = dict(regime=regime,cost=cost,sessions=n)
                a,b = [groups[regime,cost,n,code] for code in CODES]
                require(len(a)==len(b)==(total if regime=="All" else REPS) and
                        len({x["path"] for x in a})==len(a) and
                        all(x["path"]==y["path"] for x,y in zip(a,b)), "Pairing mismatch")
                for rows in (a,b):
                    summaries.append(dict(**key,code=rows[0]["code"],**summary(rows)))
                delta = [round(float(y["balance"])-float(x["balance"]),6) for x,y in zip(a,b)]
                pairs.append(dict(**key,paths=len(a),p12_higher=sum(v>0 for v in delta),
                    tied=delta.count(0),s06_higher=sum(v<0 for v in delta),
                    median_p12_minus_s06=round(median(delta),6),
                    both_lost=sum(max(float(x["balance"]),float(y["balance"]))<1000 for x,y in zip(a,b)),
                    both_won=sum(min(float(x["balance"]),float(y["balance"]))>1000 for x,y in zip(a,b))))
    pace.save("summary",summaries,DOC)
    pace.save("paired",pairs,DOC)
    print("Verified",total,"markets,",len(raw),"results,",len(days),"daily rows")


if __name__=="__main__":
    main()
