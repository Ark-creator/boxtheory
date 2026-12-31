"""Check the saved study against its plan and recompute totals from the ledgers."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_faswitch import read,save,require,panel,PRIMARY,MAX,trail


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
            if t["period"]=="23":
                require(t["strong"]=="False" and float(t["tier"])<=1.750001 and t["kind"]=="breakout",
                        "Incorrect breakout risk")
            require((trail(t["pattern"],t["branch"],t["code"].split("-")[0]) is not None)
                    ==(t["trail_eligible"]=="True"),"Trail route")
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
        pair = trail(index[k]["pattern"],index[k]["branch"],k[0].split("-")[0])
        require(pair==(float(t["trigger"]),float(t["distance"])),"Wrong trailing parameters")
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
    for name,count in (("history",64),("results",9216),("windows",1344),
                       ("quotes/fixed",16),("quotes/delay",1024)):
        g = read(name)
        require(len(g)==count,"Count "+name)
        for t in g:
            close(float(t["net"])+1000,t["balance"])
            if "first_net" in t:
                close(float(t["first_net"])+float(t["second_net"]),t["net"])
            code = t.get("code","F120-P35").split("-")[0]
            cap = MAX[code]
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

def summarize():
    rows = read("results")
    summary = read("summary")
    costs = ("base","stress")
    history = {(x["model"],x["cost"],x["phase"]):x for x in read("history")}
    gaps = read("gaps/summary")
    require(len(gaps)==24,"Gap matrix")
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
                higher = sum(float(r["net"])>max(float(table[k][i]["net"])for k in ("A120","F120"))for i,r in g.items())
                close(s["ahead_both"],higher)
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
    for model in MAX:
        code = model+"-P35"
        for d in ("short","long"):
            g = [t for t in summary if t["code"]==code and t["design"]==d and t["regime"]!="All"]
            by = {(t["cost"],t["regime"]):float(t["median"])for t in g}
            regimes = sorted({r for c,r in by})
            require(len(by)==24 and len(regimes)==12,"Missing conditions")
            coverage.append(dict(model=model,design=d,positive_both=sum(min(by[c,r]for c in costs)>0 for r in regimes),
                                 worst_median=min(by.values())))
        if model not in PRIMARY:
            continue
        u = [t for t in summary if t["code"]==code and t["regime"]=="All"]
        q = [float(t["median"])for t in read("quotes/historical-summary") if t["code"]==code]
        w = [float(t["median"])for t in read("window-summary")if t["code"]==code]
        require((len(u),len(q),len(w))==(4,4,2),"Missing tests")
        loss, = [float(t["max_loss_pct"])for t in gaps if t["code"]==code and float(t["jump_pct"])==2.]
        tests = dict(full_net=all(float(history[model,c,"base"]["net"])>float(history["J18",c,"base"]["net"]) for c in costs),
                     drawdown=all(float(history[model,c,"base"]["dd_pct"])<=10 for c in costs),
                     july=all(float(history[model,c,"late"]["net"])>0 for c in costs),rolling=min(w)>0,
                     quotes=min(q)>0,jump=loss<=10,every_condition=all(t["positive_both"]==12 for t in coverage if t["model"]==model),
                     paired=all(int(t["ahead_both"])*2>int(t["runs"])for t in u))
        checks.append(dict(code=code,**tests,hits=sum(tests.values()),passed=all(tests.values())))
    save("coverage",coverage)
    save("checks",checks)
    print(checks)


if __name__=="__main__":
    tape = read("quotes/fixed")+read("quotes/delay")
    ledgers()
    samples()
    summarize()
