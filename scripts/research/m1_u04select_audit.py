"""Reconcile paired accounts and separate volume, exit and trade-selection effects."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04select as first
import m1_u04select_guard as follow
from m1_u04select import require


def index(rows, *cols):
    by = {tuple(t[k] for k in cols):t for t in rows}
    require(len(rows)==len(by),"Duplicate key")
    return by


def ledger(m):
    history = index(m.read("history"),"model","phase","cost")
    trades = defaultdict(dict)
    for t in m.read("trades"):
        account = t["code"].split("-")[0],t["phase"],t["cost"]
        key = t["opened"],int(t["side"]),float(t["entry"])
        usd,lots = float(t["usd"]),float(t["lots"])
        fee = .07 if t["cost"]=="base" else .14
        require(abs(usd-lots*(key[1]*(float(t["exit"])-key[2])-fee))<1.e-6,"Cash mismatch")
        require(key not in trades[account] and int(t["opened"][11:13]) in (*range(9,12),*range(15,19)),
                "Trading hours or entry key")
        require(float(t["gross_at_order"])<=m.LIMITS[account[0]]+.000001,"Exposure")
        trades[account][key] = t
    attr,components = [],[]
    for account,r in history.items():
        name,phase,cost = account
        a = trades[account]
        tag = dict(model=name,phase=phase,cost=cost)
        require(len(a)==int(r["trades"]) and abs(sum(float(t["usd"]) for t in a.values())-
                float(r["net"]))<.00001,"Ledger mismatch")
        for label,group in (("all",a.values()),("flagged",[t for t in a.values() if t["strong"]=="True"]),
                            ("other",[t for t in a.values() if t["strong"]=="False"]),
                            ("override",[t for t in a.values() if t["selected"]=="True"])):
            days = defaultdict(float)
            months = defaultdict(float)
            for t in group:
                days[t["opened"][:10]] += float(t["usd"])
                months[t["opened"][:7]] += float(t["usd"])
            net = sum(days.values())
            components.append(dict(**tag,group=label,trades=len(group),buys=sum(t["side"]=="1" for t in group),
                sells=sum(t["side"]=="-1" for t in group),net=round(net,6),
                sell_net=round(sum(float(t["usd"]) for t in group if t["side"]=="-1"),6),
                median_lots=median(float(t["lots"]) for t in group) if group else None,
                profit_months=sum(x>0 for x in months.values()),months=len(months),
                excluding_best_3_days=round(net-sum(sorted(days.values(),reverse=True)[:3]),6)))
        ref = m.parent(name)
        if ref==name:
            continue
        b = trades[ref,phase,cost]
        common = a.keys()&b.keys()
        size = exits = 0.
        for key in common:
            x,y = a[key],b[key]
            l,k = float(x["lots"]),float(y["lots"])
            u,v = float(x["usd"])/l,float(y["usd"])/k
            size += (l-k)*(u+v)/2
            exits += (u-v)*(l+k)/2
        added = sum(float(a[t]["usd"]) for t in a.keys()-common)
        omitted = sum(float(b[t]["usd"]) for t in b.keys()-common)
        delta = float(r["net"])-float(history[ref,phase,cost]["net"])
        require(abs(delta-size-exits-added+omitted)<1.e-5,"Unreconciled profit")
        attr.append(dict(**tag,reference=ref,shared=len(common),added=len(a)-len(common),
                    missing=len(b)-len(common),size_change=round(size,6),exit_change=round(exits,6),
                    new_net=round(added,6),missing_net=round(omitted,6),change=round(delta,6)))
    m.save("effects",attr)
    m.save("components",components)
    return history


def audit(m,h):
    sim = {r["model"]:r for r in m.read("summary") if r.get("design","All")=="All"
           and r.get("regime","All")=="All"}
    quotes = index(m.read("quotes/summary"),"model","scenario")
    gaps = {t["code"].split("-")[0]:float(t["max_loss_pct"])
            for t in m.read("gaps" if m is follow else "gaps/summary") if float(t["jump_pct"])==2.}
    paths = index(m.read("results"),"model","cost","sha256")
    prices = {t["sha256"] for t in m.read("prices")}
    require(len(prices)==576 and len(paths)==1152*len(m.panel()),"Wrong coverage")
    tests = []
    for name in (*m.BENCH,*m.NEW):
        ref = m.parent(name)
        group = sim[name]
        a,b = [[paths[name,c,p] for p in sorted(prices)] for c in ("base","stress")]
        require(sum(min(float(t["net"]) for t in pair)>0 for pair in zip(a,b))==int(group["both_costs"])
                and sum(min(float(t[k]) for t in pair for k in ("first_net","second_net"))>0
                        for pair in zip(a,b))==int(group["halves_both_costs"])
                and max(float(t["dd_pct"]) for t in a+b)==float(group["worst_dd"])
                and max(float(t["peak_flat"]) for t in a+b)==float(group["max_flat"])
                and abs(median(float(t["net"]) for t in a)-float(group["median"]))<1.e-5
                and abs(median(float(t["net"]) for t in b)-float(group["high_median"]))<1.e-5,
                "Summary mismatch")
        if name==ref:
            continue
        def improved(phase):
            return all(float(h[name,phase,c]["net"])>max(0.,float(h[ref,phase,c]["net"]))
                       for c in ("base","stress"))
        checks = dict(full_profit=improved("base"),july_profit=improved("late"),
            older_nonnegative=all(float(h[name,"older",c]["net"])>=0 for c in ("base","stress")),
            history_dd=float(h[name,"base","base"]["dd_pct"])<=float(h[ref,"base","base"]["dd_pct"]),
            both_costs=int(group["both_costs"])>int(sim[ref]["both_costs"]),
            path_medians=min(float(group[k]) for k in ("median","high_median"))>0,
            simulated_dd=float(group["worst_dd"])<=float(sim[ref]["worst_dd"]),
            quotes=min(float(quotes[name,s]["median"]) for s in ("jitter","jitter_stress"))>0,
            gap=gaps[name]<=10.)
        tests.append(dict(model=name,reference=ref,**checks,passed=sum(checks.values()),total=len(checks),
                          passed_all=all(checks.values())))
    m.save("checks",tests)
    print(m.DOC.name,[(r["model"],r["passed"]) for r in tests])
    return prices


if __name__=="__main__":
    a,b = ledger(first),ledger(follow)
    require(audit(first,a).isdisjoint(audit(follow,b)),"Price histories repeated")
