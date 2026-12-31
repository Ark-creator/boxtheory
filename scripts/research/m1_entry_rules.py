"""Entry-only comparisons for the MT5 L21 study. No platform access."""
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_adds_rules import AddPolicy
from m1_execution_study import selections, require, stamp
from m1_lab import label, DAY

LABELS = {
    "L21":"Original entries",
    "F01":"Regular signals only",
    "F02":"Confirmed breakouts only",
    "F03":"Breakouts from 14:00",
    "F04":"Sell breakouts only",
    "F05":"M30 confirms breakout",
    "F06":"Four ordered moving averages",
    "F07":"Within 3 ATR of SMA25",
    "F08":"Above or at median quote activity",
    "F09":"Breakout friction up to 20% of ATR",
    "F10":"Sell breakouts from 14:00",
}
FIXED = [AddPolicy(k,description=v) for k,v in LABELS.items()]
WF = AddPolicy("WF1",description="Monthly choice from prior 60 sessions")
CASES = FIXED+[WF]
MONTHS = [f"2026-{n:02}" for n in range(2,13)]


def gates(m,i,p,m30):
    """i is the decision minute. Only its timestamp may enter the calculation."""
    if p.period != 1:
        return ("F01", *tuple(LABELS)[3:])
    t = int(m["time"][i])
    require(i>=201 and t-int(m["time"][i-201])==201*60
            and t//DAY==int(m["time"][i-201])//DAY, "Incomplete indicator history")
    side = p.side
    late,sell = t%DAY >= 14*3600, side==-1
    prices = m["close"]
    ma = [round(float(prices[i-1-n:i-1].mean()),8) for n in (25,50,100,200)]
    activity = np.median(m["tick_volume"][i-31:i-1])
    require(activity>0 and p.atr>0, "Missing activity or range")
    checks = (
        True, late, sell, m30==side,
        all(side*(a-b)>0 for a,b in zip(ma,ma[1:])),
        side*(prices[i-1]-ma[0]) <= 3*p.atr+1e-9,
        m["tick_volume"][i-1]>=activity,
        .49 <= .20*p.atr+1e-9,
        late and sell,
    )
    return tuple(k for k,ok in zip(tuple(LABELS)[2:],checks,strict=True) if ok)


def inputs(study):
    selected,hot = selections(study)
    base = selected["E06"]
    plans = {name:{} for name in LABELS}
    plans["L21"] = base
    for i,p in base.items():
        for key in gates(study.f.m,i,p,study.model.body[30][study.idx[i]]):
            plans[key][i] = p
    require(plans["F01"] | plans["F02"] == base
            and not plans["F01"].keys() & plans["F02"].keys(), "Signal partition")
    require(plans["F10"].keys()==plans["F03"].keys() & plans["F04"].keys(),"Joint filter")
    return plans,hot


def daily(days,ledger):
    """Reconstruct realized, net day returns. All positions are flat by session end."""
    pnl,n = Counter(),Counter()
    for tr in ledger:
        d = tr["closed"]//DAY
        require(d==tr["opened"]//DAY, "Overnight position")
        pnl[d] += tr["usd"]
        n[d] += 1
    equity,series = 1000.,{}
    for d in days:
        require(equity+pnl[d]>0, "Account failed")
        series[d] = (math.log1p(pnl[d]/equity),n[d])
        equity += pnl[d]
    require(sum(c for _,c in series.values())==len(ledger),"Missing session")
    return series


def choose(series,month):
    """No look-ahead. Only completed observations up to the prior month are ranked."""
    boundary = label(month+"-01")//DAY
    days = sorted(d for d in series["L21","base"] if d<boundary)[-60:]
    require(len(days)==60,"Insufficient ranking history")
    ranks = []
    for name in LABELS:
        row = dict(month=month,test=name,start=stamp(days[0]*DAY)[:10],
                   last=stamp(days[-1]*DAY)[:10],sessions=len(days))
        for mode in ("base","stress"):
            values = [series[name,mode][d] for d in days]
            row[mode+"_pct"] = 100*math.expm1(math.fsum(r for r,_ in values))
            row[mode+"_count"] = sum(n for _,n in values)
        row["score_pct"] = min(row["base_pct"],row["stress_pct"])
        row["eligible"] = min(row["base_count"],row["stress_count"])>=30
        ranks.append(row)
    winner = max((r for r in ranks if r["eligible"] and r["score_pct"]>0),
                 key=lambda r:r["score_pct"],default=None)
    key = winner["test"] if winner else "L21"
    for row in ranks:
        row.update(selected=row["test"]==key,fallback=winner is None)
    return key,ranks


def apply_schedule(m,plans,schedule):
    require(list(schedule)==MONTHS and set(schedule.values())<=set(LABELS), "Invalid schedule")
    return {i:p for i,p in plans["L21"].items()
            if i in plans[schedule[stamp(m["time"][i])[:7]]]}
