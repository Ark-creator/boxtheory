"""Validate published results and apply the preselected comparison criteria."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_u04blend import BRANCHES,read,save,require,TIERS,chosen,unpack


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
    for name,size in (("results",18432),("quotes/paths",1152),("windows",4512),("history",60),
                      ("development",228),("quotes/fixed",72),("quotes/delay",768),("removals",25),
                      ("diagnostic",6144),("diagnostic-quotes",325),("long-results",3072),("quotes/omissions",3900)):
        rows = read(name)
        require(len(rows)==size,"Sample size "+name)
        for t in rows:
            require(abs(float(t["balance"])-1000.-float(t["net"]))<1e-5,"Balance")
            if "first_net" in t:
                require(abs(float(t["first_net"])+float(t["second_net"])-float(t["net"]))<1.e-5,
                        "Periods")
            key = "gross_max" if "gross_max" in t else "peak_gross"
            if t["model"]!="U04":
                limit = 4
                require(float(t[key])<=limit+1e-6,"Gross exposure")
            if t["model"].startswith("J") and not t["model"].endswith("D1") and t.get("stopout")!="1":
                require(abs(sum(float(t[k+"_net"])for k in BRANCHES)-float(t["net"]))<1e-5 and
                        sum(int(t[k+"_trades"])for k in BRANCHES)==int(t["trades"]),"Unbalanced branches")
            if "buy_net" in t and t["stopout"]=="0":
                require(abs(float(t["buy_net"])+float(t["sell_net"])-float(t["net"]))<1e-5,"Sides")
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


    seen = set()
    for n,size in (("draws",768),("long-draws",384),("early-draws",192)):
        draws = read(n)
        hashes = {t["sha256"] for t in draws}
        require(len(hashes)==size==len(draws) and not hashes.intersection(seen),"Repeat draw")
        seen.update(hashes)
    require(max(int(i) for t in read("early-draws")for i in t["blocks"].split())<=101,
            "Invalid development block")
    require(min(t[k]for t in read("long-draws") for k in ("first","second"))>="2026-07-01",
            "Invalid second sample")
    require(len(read("early-paths"))==7296 and len(read("selection"))==16,"Development")
    for name,summary,key in (("long-results","long-summary","model"),("diagnostic","diagnostic-summary","code")):
        raw = read(name)
        for t in read(summary):
            g = [r for r in raw if t[key]==r[key] and r["cost"]==t["cost"] and t["regime"] in ("All",r["regime"])]
            require(len(g)==int(t["runs"]) and abs(median(float(r["net"])for r in g)-float(t["median"]))<1e-5
                    and int(t["profitable"])==sum(float(r["net"])>0 for r in g),"Summary "+name)


def breadth():
    table = []
    for sample in ("summary","long-summary"):
        rows = read(sample)
        by_code = defaultdict(dict)
        for r in rows:
            if r["regime"]!="All":
                by_code[r.get("code",r["model"]+"-P35")][r["regime"],r["cost"]] = float(r["median"])
        for code,values in by_code.items():
            regimes = sorted({r for r,c in values})
            require(len(regimes)==12 and len(values)==24,"Regime count")
            def green(r,c):
                return values[r,c]>0
            worst = min(values,key=values.get)
            table.append(dict(sample=sample,code=code,base_positive=sum(green(r,"base")for r in regimes),
                stress_positive=sum(green(r,"stress")for r in regimes),
                positive_both=sum(green(r,"base")and green(r,"stress") for r in regimes),
                worst_type=worst[0],worst_cost=worst[1],worst_median=values[worst]))
    save("breadth",table)
    return {r["code"]:r["positive_both"] for r in table if r["sample"]=="summary"}


def gates():
    model = chosen()
    marks = {(t["code"],t["cost"]):t for t in read("summary")if t["regime"]=="All"}
    hist = {(t["code"],t["phase"]):float(t["net"]) for t in read("history")}
    quotes = {t["code"]:float(t["net"])for t in read("quotes/fixed")if t["scenario"]=="main"}
    delays = {t["code"]:float(t["median"])for t in read("quotes/historical-summary")if t["scenario"]=="jitter"}
    gaps = {t["code"]:float(t["max_loss_pct"])for t in read("gaps/summary")if float(t["jump_pct"])==2}
    wide = breadth()
    pick, = [r for r in read("selection") if r["selected"]=="True"]
    rows = []
    for p in TIERS:
        code,ref = model+"-"+p,"G15-"+p
        dd = {t["code"]:float(t["dd_pct"])for t in read("history")if t["phase"]=="base"}
        flags = dict(eligible=pick["eligible"]=="True",keeps_u04_net=hist[code,"base"]>=hist["U04-"+p,"base"],
                     history_dd=dd[code]<=dd[ref],july_positive=hist[code,"late"]>0,
                     stressed_history_positive=hist[code,"stress"]>0,every_market_positive=wide[code]==12,
                     both_halves_better=all(int(marks[code,c]["both_positive"])>int(marks[ref,c]["both_positive"])
                             for c in ("base","stress")),
                     recorded_net=quotes[code]>0,median_delay_net=delays[code]>0,gap_within_limit=gaps[code]<=10.)
        require(len(flags)==10,"Planned criteria")
        rows.append(dict(code=code,**flags,hits=sum(flags.values()),passed=all(flags.values())))
    save("checks",rows)
    for t in rows:
        print(t["code"],"failed checks",*[k for k,value in t.items() if not value and k!="passed"])


def followup(prefix="followup",candidate="J17",count_models=3):
    prior = ["draws","early-draws","long-draws"]
    if candidate=="J18":
        prior.append("followup-draws")
    main = {r["sha256"] for k in prior for r in read(k)}
    hashes = {r["sha256"] for r in read(prefix+"-draws")}
    require(len(hashes)==192 and not hashes.intersection(main),"Reused draw")
    for name,count in (("history",5),("quotes",65),("results",384)):
        rows = read(prefix+"-"+name)
        require(len(rows)==count*count_models,"Follow-up coverage")
        for t in rows:
            require(abs(float(t["balance"])-1000.-float(t["net"]))<1e-5 and
                  float(t.get("gross_max",t.get("peak_gross")))<=4.000001,"Budget or cash")
            if t["model"]==candidate:
                require(abs(sum(float(t[k+"_net"])for k in BRANCHES)-float(t["net"]))<1e-5,
                        "Follow-up branch accounting")
    for t in read(prefix+"-summary"):
        g = [r for r in rows if t["model"]==r["model"] and r["cost"]==t["cost"] and t["regime"] in ("All",r["regime"])]
        require(len(g)==int(t["runs"]) and abs(median(float(r["net"])for r in g)-float(t["median"]))<1e-5 and
                int(t["profitable"])==sum(float(r["net"])>0 for r in g) and
                int(t["both_positive"])==sum(min(float(r["first_net"]),float(r["second_net"]))>0 for r in g),
                "Follow-up summaries")
    trail = {"shock","swing","mixed"} if candidate=="J18" else {"shock","swing"}
    for src,ledger,key,value in (("quotes","quote-trades","scenario","main"),
                                  ("history","trades","phase","base")):
        row, = [t for t in read(prefix+"-"+src) if t[key]==value and t["model"]==candidate]
        trades = read(prefix+"-"+ledger)
        require(len(trades)==int(row["trades"]) and
             abs(sum(float(t["usd"])for t in trades)-float(row["net"]))<1e-5 and
             all(float(t["gross_at_order"])<=float(t["ceiling"])+1e-6 and
                (candidate!="J18" or float(t["factor"])==1.) and
                (t["branch"] in trail or t["sl"]==t["original_sl"])for t in trades),
             "Follow-up ledger")


def history_breakdown():
    table = []
    for sample in ("trades","quotes/trades"):
        groups = defaultdict(list)
        for t in read(sample):
            for field,key in (("month",t["opened"][:7]),("side",t["side"]),("size_factor",t["factor"]),
                              ("branch",t["branch"]),("setup",t["kind"]),("exit",t["reason"]),("all","all")):
                groups[t["code"],field,key].append(t)
        for (c,feature,value),g in groups.items():
            net = sum(float(r["usd"])for r in g)
            costs = sum(float(r["friction"])for r in g)
            daily = defaultdict(float)
            for r in g:
                daily[r["opened"][:10]]+=float(r["usd"])
            table.append(dict(source=sample,code=c,field=feature,value=value,trades=len(g),
                      active_days=len(daily),positive_days=sum(v>0 for v in daily.values()),
                      wins=sum(float(r["usd"])>0 for r in g),net=round(net,6),
                      friction=round(costs,6),net_before_friction=round(net+costs,6),
                      net_less_best_three_days=round(net-sum(sorted(daily.values(),reverse=True)[:3]),6),
                      median_lots=median(float(r["lots"])for r in g)))
    save("breakdown",table)


if __name__=="__main__":
    reconcile()
    followup()
    followup("exits","J18",4)
    gates()
    history_breakdown()
