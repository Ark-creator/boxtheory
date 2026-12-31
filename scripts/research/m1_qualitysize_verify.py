"""Check the saved study against its plan and recompute totals from the ledgers."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_qualitysize import RULES,read,save,require,panel,NEW,LIMITS,PROTECTED,parent,mode


def close(x,y):
    require(abs(float(x)-float(y))<1.e-5,f"Mismatch {x} and {y}")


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
            name = t["code"].split("-")[0]
            if name in PROTECTED:
                close(t["ceiling"],float(t["factor"])*LIMITS[name])
            eligible = True
            require(t["parent"]==parent(name) and t["sizing_mode"]==mode(name),"Entry family")
            original = float(t["original_factor"])
            f = float(t["factor"])
            require(f<=original or (t["restored"]=="True" and t["sizing_mode"]=="R" and f==.75 and original==.5 and t["adverse"]=="False" and int(t["quality"])>=3),"Unexpected boost")
            require(not (set(t["flags"].split()) & set(RULES[name])),"Filled excluded order")
            require(eligible==(t["trail_eligible"]=="True"),"Trail eligibility")
            groups[key(t)].append(t)
        for t in read(archive):
            if t.get("scenario","main") not in ("main","stress"):
                continue
            g = groups.pop(key(t),[])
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


def samples(tape):
    prices = read("prices")
    require(len(prices)==len({r["sha256"]for r in prices})==576,"Price coverage")
    for t in prices:
        days = t["dates"].split()
        require(len(days)==42 and (t["design"]!="long" or
           (min(days)>="2026-07-01" and len(set(days))==42)),"Block coverage")
    for name,count in (("history",96),("results",13824),("windows",2016),
                       ("quotes/fixed",24),("quotes/delay",1536)):
        g = read(name)
        require(len(g)==count,"Count "+name)
        for t in g:
            close(float(t["net"])+1000,t["balance"])
            if "first_net" in t:
                close(float(t["first_net"])+float(t["second_net"]),t["net"])
            code = t["code"].split("-")[0]
            cap = LIMITS[code] or float("inf")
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

def matched_costs(rows):
    out,wins = [],{}
    for design in ("short","long","all"):
        for name in LIMITS:
            g = [t for t in rows if t["code"]==name+"-P35" and design in ("all",t["design"])]
            pairs = [{(t["draw"],t["regime"]):t for t in g if t["cost"]==c}for c in ("base","stress")]
            x,y = [{k:float(t["net"])for k,t in table.items()}for table in pairs]
            require(x.keys()==y.keys() and len(x)==dict(short=384,long=192,all=576)[design],"Cost pairing")
            n = wins[design,name] = sum(min(x[k],y[k])>0 for k in x)
            out.append(dict(design=design,model=name,runs=len(x),positive=sum(v>0 for v in x.values()),
                            high_positive=sum(v>0 for v in y.values()),both_costs=n,
                            median=round(median(x.values()),6),high_median=round(median(y.values()),6),
                            worst_dd=max(float(t["dd_pct"])for t in g),worst_net=min(min(x.values()),min(y.values())),
                            max_flat=max(float(t["peak_flat"])for t in g),
                            halves_both_costs=sum(all(min(float(by[k]["first_net"]),float(by[k]["second_net"]))>0
                                                       for by in pairs)for k in x),
                            median_fills=median(int(t["trades"])for t in pairs[0].values()),
                            high_median_fills=median(int(t["trades"])for t in pairs[1].values())))
    save("matched-costs",out)
    return wins


def summarize():
    rows = read("results")
    summary = read("summary")
    costs = ("base","stress")
    history = {(x["model"],x["cost"],x["phase"]):x for x in read("history")}
    gaps = read("gaps/summary")
    require(len(gaps)==36,"Gap matrix")
    for t in gaps:
        ref = history[t["code"].split("-")[0],"base","base"]
        for k in ("trades","trail_updates","peak_gross","above_four"):
            close(t[k],ref[k])
    pairs,coverage,checks = [],[],[]
    for d in ("short","long"):
        for c in costs:
            count = 384 if d=="short" else 192
            table = {}
            for code in panel():
                g = {(r["draw"],r["regime"]):r for r in rows if (r["design"],r["cost"],r["code"])==(d,c,code)}
                require(len(g)==count,"Incomplete simulation grid")
                table[code.split("-")[0]] = g
            for model,g in table.items():
                s, = [t for t in summary if (t["code"],t["cost"],t["design"],t["regime"])==
                        (model+"-P35",c,d,"All")]
                higher = sum(float(r["net"])>float(table[parent(model)][i]["net"])for i,r in g.items())
                close(s["higher_net"],higher)
                close(s["max_dd"],max(float(t["dd_pct"])for t in g.values()))
                for against,ref in table.items():
                    if against==model:
                        continue
                    net = [float(g[i]["net"])-float(ref[i]["net"])for i in g]
                    dd = [float(g[i]["dd_pct"])-float(ref[i]["dd_pct"])for i in g]
                    pairs.append(dict(design=d,cost=c,model=model,against=against,paths=len(net),
                        higher=sum(v>0 for v in net),lower_drawdown=sum(v<0 for v in dd),
                        joint=sum(x>0 and y<0 for x,y in zip(net,dd)),median_net_change=round(median(net),6),
                        median_dd_change=round(median(dd),6)))
    save("paired",pairs)
    wins = matched_costs(rows)
    for model in LIMITS:
        code = model+"-P35"
        for d in ("short","long"):
            g = [t for t in summary if t["code"]==code and t["design"]==d and t["regime"]!="All"]
            by = {(t["cost"],t["regime"]):float(t["median"])for t in g}
            regimes = sorted({r for c,r in by})
            require(len(by)==24 and len(regimes)==12,"Missing conditions")
            coverage.append(dict(model=model,design=d,positive_both=sum(min(by[c,r]for c in costs)>0 for r in regimes),
                                 worst_median=min(by.values())))
        if model not in NEW:
            continue
        u = [t for t in summary if t["code"]==code and t["regime"]=="All"]
        q = [float(t["median"])for t in read("quotes/historical-summary") if t["code"]==code]
        w = [float(t["median"])for t in read("window-summary")if t["code"]==code]
        require((len(u),len(q),len(w))==(4,4,2),"Missing tests")
        loss, = [float(t["max_loss_pct"])for t in gaps if t["code"]==code and float(t["jump_pct"])==2.]
        tests = dict(full_net=all(float(history[model,c,"base"]["net"])>float(history[parent(model),c,"base"]["net"]) for c in costs),
                     drawdown=all(float(history[model,c,"base"]["dd_pct"])<=10 for c in costs),
                     july=all(float(history[model,c,"late"]["net"])>max(0.,float(history[parent(model),c,"late"]["net"])) for c in costs),rolling=min(w)>0,
                     quotes=min(q)>0,jump=loss<=10,every_condition=all(t["positive_both"]==12 for t in coverage if t["model"]==model),
                     paired=all(wins[d,model]>wins[d,parent(model)] for d in ("short","long")))
        checks.append(dict(code=code,**tests,hits=sum(tests.values()),passed=all(tests.values())))
    save("coverage",coverage)
    save("checks",checks)
    print(checks)


if __name__=="__main__":
    tape = read("quotes/fixed")+read("quotes/delay")
    ledgers()
    samples(tape)
    summarize()
