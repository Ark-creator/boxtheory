"""Check the saved study against its plan and recompute totals from the ledgers."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18guard import read,save,require,panel,chosen
from m1_j18guard_fit import rank


def close(x,y):
    require(abs(float(x)-float(y))<1.e-5,f"Mismatch {x} and {y}")


def training():
    dev = read("development")
    for t in dev:
        for f in ("net","dd_pct"):
            t[f]=float(t[f])
        for f in ("block","trades"):
            t[f]=int(t[f])
    require(all(x["last"]<"2026-07-01" for x in dev),"Selection used late dates")
    require([{k:str(v)for k,v in r.items()}for r in rank(dev)]==read("selection"),"Ranking changed")


def ledgers():
    for archive,trades in (("history","trades"),("quotes/fixed","quotes/trades")):
        def key(r):
            return (r["code"],r["scenario"]) if archive!="history" else (r["code"],r["cost"],r["phase"])
        groups = defaultdict(list)
        for t in read(trades):
            fee = .14 if t.get("scenario",t.get("cost"))=="stress" else .07
            s = int(t["side"])
            close(t["usd"],float(t["lots"])*(s*(float(t["exit"])-float(t["entry"]))-fee))
            require(s*(float(t["sl"])-float(t["original_sl"]))>=0,"Looser stop")
            require(float(t["planned"])<=float(t["basis"])*.035+.000001 and
                float(t["portfolio_pct"])<=4.000001 and float(t["projected_day_pct"])>=-4.000001
                and float(t["gross_at_order"])<=float(t["ceiling"])+.000001,"Planned exposure")
            groups[key(t)].append(t)
        for t in read(archive):
            if t.get("scenario","main") not in ("main","stress"):
                continue
            g = groups.pop(key(t))
            close(t["net"],sum(float(x["usd"])for x in g))
            require(len(g)==int(t["trades"]),"Fill count")
        require(not groups,"Extra trades")
    index = {(r["code"],r["cost"],r["opened"]):r for r in read("trades") if r["phase"]=="base"}
    stops = {k:t["original_sl"]for k,t in index.items()}
    for t in read("stops"):
        k = t["code"],t["cost"],t["opened"]
        require(index[k]["trail_eligible"]=="True" and t["opened"]<t["moved"]<=index[k]["closed"] and
            int(t["side"])*(float(t["new"])-float(t["old"]))>0,"Stop timing")
        close(stops[k],t["old"])
        stops[k]=t["new"]
    for k,v in stops.items():
        close(v,index[k]["sl"])


def samples():
    prices = read("prices")
    require(len(prices)==len({r["sha256"]for r in prices})==576,"Price coverage")
    for t in prices:
        days = t["dates"].split()
        require(len(days)==42 and (t["design"]!="long" or
           (min(days)>="2026-07-01" and len(set(days))==42)),"Block coverage")
    for name,count in (("history",32),("results",4608),("diagnostic-results",2304),("windows",672),
                       ("quotes/paths",96),("quotes/fixed",24),("quotes/delay",512)):
        g = read(name)
        require(len(g)==count,"Count "+name)
        for t in g:
            close(float(t["net"])+1000,t["balance"])
            if "first_net" in t:
                close(float(t["first_net"])+float(t["second_net"]),t["net"])
            require(float(t.get("gross_max",t.get("peak_gross")))<=4.000001,"Cap")
    for source,summary,fields in (("results","summary",("design","cost","code","regime")),
           ("windows","window-summary",("cost","code")),("quotes/paths","quotes/summary",("scenario","code")),
           ("diagnostic-history","diagnostic-summary",("sample","cost","rule"))):
        raw = read(source)
        if source=="diagnostic-history":
            require(len(raw)==612,"Diagnostic coverage")
            raw.extend(dict(x,sample=x["design"]) for x in read("diagnostic-results"))
        for t in read(summary):
            g = [r for r in raw if all(t[k] in (r[k],"All") for k in fields)]
            require(len(g)==int(t["runs"]) and sum(float(r["net"])>0 for r in g)==int(t["positive"]),"Group size")
            close(t["median"],median(float(r["net"])for r in g))
            if "both" in t:
                close(t["both"],sum(min(float(x["first_net"]),float(x["second_net"]))>0 for x in g))
    # At standard costs, verify the separate filter tests against the two complete strategies.
    for t in read("diagnostic-history"):
        if t["cost"]!="base" or t["sample"]=="older":
            continue
        code = "J18-P35" if t["rule"]=="cost_only" else chosen()+"-P35"
        a = t["sample"]
        if a=="windows":
            ref = [r for r in windows if r["code"]==code and r["cost"]=="base" and r["start"]==t["id"]]
        elif a in ("quotes","variable"):
            ref = [r for r in tape if r["code"]==code and r["scenario"]==("main" if a=="quotes" else "jitter")
                   and (r["sample"] or "0")==t["id"]]
        else:
            ref = [r for r in hist if r["code"]==code and r["cost"]=="base" and r["phase"]==a]
        row, = ref
        for field in ("net","dd_pct","trades"):
            close(t[field],row[field])


def screen():
    candidate = chosen()+"-P35"
    costs = ("base","stress")
    h = {(r["code"],r["cost"],r["phase"]):r for r in hist}
    g = {t["scenario"]:float(t["median"])for t in read("quotes/historical-summary") if t["code"]==candidate}
    gap, = [float(t["max_loss_pct"])for t in read("gaps/summary") if t["code"]==candidate and float(t["jump_pct"])==2]
    stats = read("summary")
    out = []
    for design in ("short","long"):
        for code in panel():
            med = {(t["regime"],t["cost"]):float(t["median"])for t in stats
                     if t["code"]==code and t["design"]==design and t["regime"]!="All"}
            regimes = sorted({reg for reg,c in med})
            require(len(med)==24 and len(regimes)==12,"Missing design")
            out.append(dict(design=design,code=code,positive_both=sum(min(med[r,c]for c in costs)>0 for r in regimes),
                            worst_median=min(med.values())))
    save("coverage",out)
    both = {(t["code"],t["design"],t["cost"]):int(t["both"])for t in stats if t["regime"]=="All"}
    ref = "J18-P35"
    checks = dict(eligible=read("selection")[0]["eligible"]=="True",
        net_matches_j18=all(float(h[candidate,c,"base"]["net"])>=float(h[ref,c,"base"]["net"])for c in costs),
        drawdown_within_j18=all(float(h[candidate,c,"base"]["dd_pct"])<=float(h[ref,c,"base"]["dd_pct"])for c in costs),
        july_positive=all(float(h[candidate,c,"late"]["net"])>0 for c in costs),
        rolling_positive=min(float(t["median"])for t in read("window-summary")if t["code"]==candidate)>0,
        recorded_positive=min(g["main"],g["stress"])>0,
        variable_positive=min(g["jitter"],g["jitter_stress"])>0,
        gap_at_most_10=gap<=10,all_conditions=min(t["positive_both"]for t in out if t["code"]==candidate)==12,
        both_halves_match_j18=all(both[candidate,d,c]>=both[ref,d,c]for d in ("short","long")for c in costs))
    save("checks",[dict(code=candidate,**checks,hits=sum(checks.values()),passed=all(checks.values()))])
    print("Screen",checks)


if __name__=="__main__":
    hist,windows,tape = read("history"),read("windows"),read("quotes/fixed")+read("quotes/delay")
    training()
    ledgers()
    samples()
    screen()
