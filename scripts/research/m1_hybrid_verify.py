"""Validate published results and apply the preselected comparison criteria."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_hybrid import read,save,require,TIERS,chosen,unpack


def reconcile():
    for name,base,fld,val in (("trades","history","phase","base"),
                               ("quotes/trades","quotes/fixed","scenario","main")):
        totals = defaultdict(float)
        for t in read(name):
            side,entry,exit,lots,usd = [float(t[k])for k in ("side","entry","exit","lots","usd")]
            require(abs(lots*(side*(exit-entry)-.07)-usd)<1.e-6,"Ledger cash")
            p = unpack(t["code"])[1]
            require(float(t["planned"])/float(t["basis"])*100<=p.ticket+1.e-5 and
                    float(t["portfolio_pct"])<=p.book+1.e-5 and
                    float(t["projected_day_pct"])>=-p.daily-1.e-5 and
                    side*(float(t["sl"])-float(t["original_sl"]))>=-1e-7,"Order risk")
            totals[t["code"]]+=usd
        for row in read(base):
            if row[fld]==val:
                require(abs(totals.pop(row["code"],0)-float(row["net"]))<1.e-5,"Unsettled balance")
        require(not totals,"Unknown trades")
    for name,size in (("results",13824),("quotes/paths",864),("windows",3384),("history",45),
                      ("development",168),("quotes/fixed",54),("quotes/delay",576),("removals",25),
                      ("diagnostic",6144),("diagnostic-quotes",480)):
        rows = read(name)
        require(len(rows)==size,"Sample size "+name)
        for t in rows:
            require(abs(float(t["balance"])-1000.-float(t["net"]))<1e-5,"Balance")
            if "first_net" in t:
                require(abs(float(t["first_net"])+float(t["second_net"])-float(t["net"]))<1.e-5,
                        "Periods")
            if t["model"].startswith("H") and t.get("stopout")!="1":
                require(abs(float(t["swing_net"])+float(t["trend_net"])-float(t["net"]))<1e-5 and
                       int(t["swing_trades"])+int(t["trend_trades"])==int(t["trades"]),"Branch attribution")
            key = "gross_max" if "gross_max" in t else "peak_gross"
            if t["model"]!="U04":
                require(float(t[key])<=6.000001,"Gross exposure")
    sim = read("results")
    groups = defaultdict(list)
    for t in sim:
        for r in (t["regime"],"All"):
            groups[t["code"],t["cost"],r].append(t)
    for t in read("summary"):
        g = groups.pop((t["code"],t["cost"],t["regime"]))
        require(len(g)==int(t["runs"]) and
                int(t["profitable"])==sum(float(x["net"])>0 for x in g) and
                int(t["both_positive"])==sum(min(float(x["first_net"]),float(x["second_net"]))>0 for x in g)
                and abs(median(float(x["net"]) for x in g)-float(t["median"]))<1e-5
                and max(float(x["dd_pct"])for x in g)==float(t["max_dd"]),"Group")
    require(not groups,"Unknown group")


def gates():
    model = chosen()
    marks = {(t["code"],t["cost"]):t for t in read("summary")if t["regime"]=="All"}
    hist = {t["code"]:float(t["net"]) for t in read("history")if t["phase"]=="late"}
    quotes = {(t["code"],t["scenario"]):float(t["median"])for t in read("quotes/summary")if t["block"]=="0"}
    rows = []
    for p in TIERS:
        code,ref = model+"-"+p,"U04-"+p
        flags = {"july_profitable":hist[code]>0}
        for cost in ("base","stress"):
            t = marks[code,cost]
            for benchmark in ("U04","V04"):
                b = marks[benchmark+"-"+p,cost]
                flags[cost+"_both_above_"+benchmark] = int(t["both_positive"])>int(b["both_positive"])
            flags[cost+"_profitable_median"] = float(t["median"])>0
            flags[cost+"_dd_le_u04"] = float(t["median_dd"])<=float(marks[ref,cost]["median_dd"])
        for k in ("main","jitter"):
            flags[k+"_quote_median_positive"] = quotes[code,k]>0
        rows.append(dict(code=code,**flags,passed=all(flags.values())))
    save("checks",rows)
    for t in rows:
        print(t["code"],"failed checks",*[k for k,value in t.items() if not value and k!="passed"])


def contributions():
    model = chosen()
    groups = defaultdict(list)
    for name,field in [("results","cost"),("quotes/paths","scenario")]:
        for t in read(name):
            if t["model"]!=model:
                continue
            for regime in ("All",t["regime"]) if name=="results" else ("All",):
                groups[name,t["profile"],t[field],regime].append(t)
    table = []
    for (name,profile,cost,regime),g in groups.items():
        for mode in ("swing","trend"):
            amount = [float(r[mode+"_net"])for r in g]
            count = [int(r[mode+"_trades"])for r in g]
            table.append(dict(source=name,profile=profile,setting=cost,regime=regime,branch=mode,runs=len(g),
                       active=sum(n>0 for n in count),profitable=sum(v>0 for v in amount),
                       mean_net=round(sum(amount)/len(g),6),median_net=round(median(amount),6),
                       total_trades=sum(count),mean_trades=round(sum(count)/len(g),6),
                       median_trades=median(count)))
    save("contributions",table)


if __name__=="__main__":
    reconcile()
    gates()
    contributions()
