"""Validate published results and apply the preselected comparison criteria."""
from collections import defaultdict
from statistics import median
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_swingentry import read,save,require,TIERS,chosen,unpack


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
                      ("order",342),("quotes/exclude-top",288),("diagnostic",6144),("diagnostic-quotes",480)):
        rows = read(name)
        require(len(rows)==size,"Sample size "+name)
        for t in rows:
            require(abs(float(t["balance"])-1000.-float(t["net"]))<1e-5,"Balance")
            if "first_net" in t:
                require(abs(float(t["first_net"])+float(t["second_net"])-float(t["net"]))<1.e-5,
                        "Periods")
            if t.get("stopout")!="1":
                require(abs(float(t["swing_net"])+float(t["trend_net"])-float(t["net"]))<1e-5 and
                       int(t["swing_trades"])+int(t["trend_trades"])==int(t["trades"]),"Branch attribution")
            key = "gross_max" if "gross_max" in t else "peak_gross"
            require(float(t[key])<=6.000001,"Gross exposure")
            if t["model"]!="H01":
                require(int(t["trend_trades"])==0,"Unexpected trend branch")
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
    tape = {r["code"]:float(r["net"]) for r in read("quotes/fixed")if r["scenario"]=="main"}
    selected, = [r for r in read("selection") if r["model"]==model]
    rows = []
    for p in TIERS:
        code,ref = model+"-"+p,"H01D2-"+p
        flags = {"eligible":selected["eligible"]=="True","july_profitable":hist[code]>0,
                 "quote_tape_profitable":tape[code]>0}
        for cost in ("base","stress"):
            t = marks[code,cost]
            b = marks[ref,cost]
            flags[cost+"_both_above_swing"] = int(t["both_positive"])>int(b["both_positive"])
            flags[cost+"_profitable_median"] = float(t["median"])>0
            flags[cost+"_dd_le_swing"] = float(t["median_dd"])<=float(marks[ref,cost]["median_dd"])
        for k in ("main","jitter"):
            flags[k+"_quote_median_positive"] = quotes[code,k]>0
        rows.append(dict(code=code,**flags,passed=all(flags.values())))
    save("checks",rows)
    for t in rows:
        print(t["code"],"failed checks",*[k for k,value in t.items() if not value and k!="passed"])


def continuity():
    """Match each simulated trade to the preceding session in the original archive."""
    schedule = {(t["path"],int(t["session"])):t["source_date"] for t in read("quotes/schedule")}
    days = sorted(set(schedule.values()))
    require(len(schedule)==48*42 and len(days)==15,"Schedule size")
    def relation(k):
        path,s = k
        ix = days.index(schedule[k])
        if ix==0 or s==1:
            return "boundary"
        return "original" if schedule[path,s-1]==days[ix-1] else "changed"
    table = []
    for mode in ("main","jitter"):
        g = [r for r in read("quotes/attribution-trades")if r["scenario"]==mode]
        pnl = defaultdict(float)
        for t in g:
            require(schedule[t["path"],int(t["session"])]==t["source_day"],"Day mapping")
            pnl[t["path"]]+=float(t["net"])
        for r in read("quotes/paths"):
            if r["scenario"]==mode and r["code"]==chosen()+"-P35":
                require(abs(pnl.pop(r["path"],0)-float(r["net"]))<1.e-5,"Source day contribution")
        require(not pnl,"Unknown account")
        for name in ("boundary","original","changed"):
            trades = [t for t in g if relation((t["path"],int(t["session"])))==name]
            table.append(dict(scenario=mode,prior_day=name,sessions=sum(relation(k)==name for k in schedule),
                      trades=len(trades),source_minutes=len({(t["source_day"],t["source_time"]) for t in trades}),
                      net_sum=round(sum(float(t["net"])for t in trades),6)))
    save("continuity",table)


if __name__=="__main__":
    reconcile()
    gates()
    continuity()
