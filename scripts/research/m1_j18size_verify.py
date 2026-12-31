"""Check the saved study against its plan and recompute totals from the ledgers."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18size import read,save,require,panel,ADAPT,LIMITS
from m1_j18size_fit import rank


def close(x,y):
    require(abs(float(x)-float(y))<1.e-5,f"Mismatch {x} and {y}")


def training():
    dev = read("development")
    for t in dev:
        for f in ("net","dd_pct"):
            t[f]=float(t[f])
        for f in ("block","trades","above_four"):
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
                and float(t["gross_at_order"])<=float(t["ceiling"] or "inf")+.000001,"Planned exposure")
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
    for name,count in (("history",72),("results",10368),("followup-results",2304),("windows",1512),
                       ("quotes/fixed",18),("quotes/delay",1152)):
        g = read(name)
        require(len(g)==count,"Count "+name)
        for t in g:
            close(float(t["net"])+1000,t["balance"])
            if "first_net" in t:
                close(float(t["first_net"])+float(t["second_net"]),t["net"])
            code = t.get("code","F120-P35").split("-")[0]
            cap = 4. if code=="J18" else LIMITS[code[1:]] if code[0] in "AF" else float("inf")
            require(float(t.get("gross_max",t.get("peak_gross")))<=cap+.000001,"Cap")
    for source,summary,fields in (("results","summary",("design","cost","code","regime")),
           ("windows","window-summary",("cost","code")),("tape","quotes/historical-summary",("scenario","code")),
           ("followup-history","followup-summary",("sample","cost","rule"))):
        raw = tape if source=="tape" else read(source)
        if source=="followup-history":
            require(len(raw)==612,"Diagnostic coverage")
            raw.extend(dict(x,sample=x["design"]) for x in read("followup-results"))
        for t in read(summary):
            g = [r for r in raw if all(t[k] in (r[k],"All") for k in fields)]
            require(len(g)==int(t["runs"]) and sum(float(r["net"])>0 for r in g)==int(t["positive"]),"Group size")
            close(t["median"],median(float(r["net"])for r in g))
            if "both" in t:
                close(t["both"],sum(min(float(x["first_net"]),float(x["second_net"]))>0 for x in g))
    for r in read("matched"):
        require(r["group"] in ("both","j18_only","adaptive_only"),"Match group")
        close(float(r["adaptive"])-float(r["ref"]),r["change"])
    result = read("results")
    for candidate in ADAPT:
        fixed = "F"+candidate[1:]
        for cost in ("base","stress"):
            for design in ("short","long"):
                g = {t["draw"]+t["regime"]:t for t in result if t["design"]==design and t["cost"]==cost
                     and t["code"]==candidate+"-P35"}
                f = {t["draw"]+t["regime"]:t for t in result if t["design"]==design and t["cost"]==cost
                     and t["code"]==fixed+"-P35"}
                require(g.keys()==f.keys() and len(g)==(384 if design=="short" else 192),"Prices")


def screen():
    h = {(r["code"],r["cost"],r["phase"]):r for r in hist}
    costs = ("base","stress")
    stats = read("summary")
    out,checks,paired = [],[],[]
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
    result = read("results")
    for name in ADAPT:
        code = name+"-P35"
        fixed = "F"+code[1:]
        gap, = [float(t["max_loss_pct"])for t in read("gaps/summary") if t["code"]==code and float(t["jump_pct"])==2]
        q = [float(t["median"])for t in read("quotes/historical-summary")if t["code"]==code]
        require(len(q)==4,"Quote scenarios")
        a,b = h[code,"base","base"],h["U04-P35","base","base"]
        tests = dict(eligible=read("selection")[0]["eligible"]=="True",
            reaches_u04_net=float(a["net"])>=float(b["net"]),lower_dd_than_u04=float(a["dd_pct"])<float(b["dd_pct"]),
            july_positive=all(float(h[code,c,"late"]["net"])>0 for c in costs),
            rolling_positive=min(float(t["median"])for t in read("window-summary")if t["code"]==code)>0,
            beats_fixed=all(float(h[code,c,"base"]["net"])>float(h[fixed,c,"base"]["net"]) and
                            float(h[code,c,"base"]["dd_pct"])<=float(h[fixed,c,"base"]["dd_pct"])for c in costs),
            quotes_positive=min(q)>0,gap_within_10=gap<=10,
            every_market=min(t["positive_both"]for t in out if t["code"]==code)==12,
            both_halves_match_j18=all(both[code,d,c]>=both[ref,d,c]for d in ("short","long")for c in costs))
        checks.append(dict(code=code,**tests,hits=sum(tests.values()),passed=all(tests.values())))
        for source in ("short","long","windows"):
            for c in costs:
                raw = windows if source=="windows" else result
                def lookup(k):
                    return {t.get("start",t.get("draw","")+t.get("regime","")):t for t in raw
                            if t["code"]==k and t["cost"]==c and t.get("design",source)==source}
                x,y = lookup(code),lookup(fixed)
                require(x.keys()==y.keys() and len(x)==dict(short=384,long=192,windows=84)[source],"Unpaired")
                delta = [float(x[k]["net"])-float(y[k]["net"]) for k in x]
                dd = [float(x[k]["dd_pct"])-float(y[k]["dd_pct"]) for k in x]
                paired.append(dict(code=code,against=fixed,source=source,cost=c,runs=len(x),
                    higher_net=sum(v>0 for v in delta),lower_dd=sum(v<0 for v in dd),
                    joint=sum(n>0 and d<0 for n,d in zip(delta,dd)),
                    median_change=round(median(delta),6),dd_pp=round(median(dd),6)))
    save("checks",checks)
    save("paired",paired)
    for t in checks:
        print(t["code"],t["hits"],"of 10")


if __name__=="__main__":
    hist,windows,tape = read("history"),read("windows"),read("quotes/fixed")+read("quotes/delay")
    training()
    ledgers()
    samples()
    screen()
