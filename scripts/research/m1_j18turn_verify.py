"""Check the saved study against its plan and recompute totals from the ledgers."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_j18turn import read,save,require,panel,ADAPT,LIMITS
from m1_j18turn_fit import rank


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
    for name,count in (("history",56),("results",8064),("random",400),("windows",1176),
                       ("quotes/fixed",14),("quotes/delay",896)):
        g = read(name)
        require(len(g)==count,"Count "+name)
        for t in g:
            close(float(t["net"])+1000,t["balance"])
            if "first_net" in t:
                close(float(t["first_net"])+float(t["second_net"]),t["net"])
            code = t.get("code","F120-P35").split("-")[0]
            cap = {**LIMITS,"J18":4.,"F48":4.8,"A120":12.,"F120":12.}[code]
            require(float(t.get("gross_max",t.get("peak_gross")))<=cap+.000001,"Cap")
    for source,summary,fields in (("results","summary",("design","cost","code","regime")),
           ("windows","window-summary",("cost","code")),("tape","quotes/historical-summary",("scenario","code"))):
        raw = tape if source=="tape" else read(source)
        for t in read(summary):
            g = [r for r in raw if all(t[k] in (r[k],"All") for k in fields)]
            require(len(g)==int(t["runs"]) and sum(float(r["net"])>0 for r in g)==int(t["positive"]),"Group size")
            close(t["median"],median(float(r["net"])for r in g))
            if "both" in t:
                close(t["both"],sum(min(float(x["first_net"]),float(x["second_net"]))>0 for x in g))
    for r in read("matched"):
        require(r["group"] in ("both","c04_only","adaptive_only"),"Match group")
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


def timing_test():
    raw = read("random")
    stats = read("timing")
    require(len(stats)==4,"Timing summary")
    for t in stats:
        key = t["code"],t["cost"]
        r, = [r for r in hist if (r["code"],r["cost"])==key and r["phase"]=="late"]
        g = [x for x in raw if (x["code"],x["cost"])==key]
        require(len(g)==int(t["runs"])==100 and sorted(int(x["seed"])for x in g)==list(range(331000,331100)),
                "Schedule coverage")
        pool = [x for x in read("trades") if x["code"]=="C04-P35" and x["cost"]==key[1]
                and x["phase"] in ("early","older") and x["pattern"]!="protect"
                and float(x["entry_atr"])+1.e-9>=3*(.49 if key[1]=="base" else .86)]
        close(t["qualified"],len(pool))
        close(t["selected"],sum(x["pattern"] in ("spike","break") for x in pool))
        close(t["rate"],float(t["selected"])/len(pool))
        for metric in ("net","dd_pct","above_four","boosted","trades"):
            suffix = "_"+metric if metric!="net" else ""
            close(t["actual"+suffix],r[metric])
            close(t["median"+suffix],median(float(x[metric])for x in g))
        close(t["actual_ahead"],sum(float(x["net"])<float(r["net"]) for x in g))
    require(len(read("components"))==168 and len(read("spread"))==140,"Diagnostic coverage")
    for x in read("spread"):
        if x["spike_count"]!="":
            close(float(x["break_only_net"])+float(x["spike_effect"]),x["net"])
            if int(x["spike_count"])==0:
                close(x["spike_effect"],0)
    gap = read("gaps/summary")
    require(len(gap)==21,"Gap tests")
    for t in gap:
        r, = [r for r in hist if r["phase"]==r["cost"]=="base" and r["code"]==t["code"]]
        close(t["trades"],r["trades"])
        close(t["above_four"],r["above_four"])


def gradual_checks():
    prices = {(t["draw"],t["regime"]):t["sha256"] for t in read("prices")}
    for name,source,n,fields in (
            ("paths",read("results"),1152,("design","draw","regime","cost")),
            ("quotes",tape,130,("scenario","sample")),
            ("spread",read("spread"),20,("phase","cost","spread"))):
        ref = {tuple(t[f] for f in fields):t for t in source if t["code"]=="T48-P35"}
        rows = read("gradual-"+name)
        require(len(rows)==len(ref)==n,"Gradual coverage")
        for t in rows:
            base = ref.pop(tuple(t[f]for f in fields))
            close(t["original_net"],base["net"])
            close(t["original_dd"],base["dd_pct"])
            close(float(t["net_change"])+float(t["original_net"]),t["net"])
            close(float(t["drawdown_change"])+float(t["original_dd"]),t["dd_pct"])
            require(float(t.get("gross_max",t.get("peak_gross")))<=4.800001,"Gradual cap")
            if name=="paths":
                require(t["sha256"]==prices[t["draw"],t["regime"]],"Unmatched path")
                close(float(t["balance"])-1000,t["net"])
                close(float(t["buy_net"])+float(t["sell_net"]),t["net"])
            elif name=="spread":
                close(float(t["break_only_net"])+float(t["spike_effect"]),t["net"])
        require(not ref,"Missing gradual pair")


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
    result = read("results")
    for name in ADAPT:
        code = name+"-P35"
        fixed = "C04-P35"
        gap, = [float(t["max_loss_pct"])for t in read("gaps/summary") if t["code"]==code and float(t["jump_pct"])==2]
        q = [float(t["median"])for t in read("quotes/historical-summary")if t["code"]==code]
        require(len(q)==4,"Quote scenarios")
        market = [t for t in stats if t["code"]==code and t["regime"]=="All"]
        timing = [t for t in read("timing") if t["code"]==code]
        require(len(market)==4 and len(timing)==2,"Cost coverage")
        def amount(model,c,phase="base",metric="net"):
            return float(h[model,c,phase][metric])
        tests = dict(eligible=read("selection")[0]["eligible"]=="True",
            full_net=all(amount(code,c)>amount("J18-P35",c) for c in costs),
            full_drawdown=all(amount(code,c,metric="dd_pct")<=amount("J18-P35",c,metric="dd_pct")for c in costs),
            july=all(amount(code,c,"late")>max(0.,amount(fixed,c,"late"))for c in costs),
            rolling_positive=min(float(t["median"])for t in read("window-summary")if t["code"]==code)>0,
            quotes_positive=min(q)>0,gap_within_10=gap<=10,
            every_market=min(t["positive_both"]for t in out if t["code"]==code)==12,
            paired_majority=all(2*int(t["ahead_c04"])>int(t["runs"]) for t in market),
            beats_random=all(float(t["actual"])>float(t["median"])for t in timing))
        require(len(tests)==10,"Screen")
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
                if source!="windows":
                    total, = [t for t in market if (t["design"],t["cost"])==(source,c)]
                    close(total["ahead_c04"],sum(v>0 for v in delta))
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
    timing_test()
    gradual_checks()
    screen()
