"""Summarize the same 42-session price paths across strategies, without refitting."""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_matched import SOURCES, CODES, COSTS, size, turn, switch, REGIMES, read,save,require,DOC,median,mean
import m1_j18guard as guard
import m1_u04adaptive as adaptive

EXTRA = ("V04-P35","G15D4-P35","J12D1-P35","K03-P35")
LATEST = CODES+EXTRA+tuple(c for c in switch.panel() if c not in CODES)
META = {c:size for c in CODES}
META.update({c:guard for c in EXTRA})
META.update({c:switch for c in LATEST if c not in META})
META["V04-P35"] = adaptive


def check(r,s):
    for k in ("balance","net","trades","dd_pct","peak_flat","buys","sells","first_net","second_net"):
        require(abs(float(r[k])-float(s[k]))<.00001,"Changed reference "+k)


def load_panel():
    by = defaultdict(dict)
    sources,labels = {},{}
    for source in SOURCES:
        for t in source.read("prices"):
            key = t["draw"],t["regime"]
            digest = t["sha256"]
            require(key not in labels and digest not in sources and len(t["dates"].split())==42,"Duplicate price")
            labels[key] = digest
            sources[digest] = source.__name__
        for x in source.read("results"):
            code = x["code"]
            if code in CODES or source is switch:
                digest = labels[x["draw"],x["regime"]]
                k = digest,x["cost"]
                require(sources[digest]==source.__name__ and k not in by[code],"Mismatched design")
                by[code][k] = x
    require(len(sources)==1728,"Incomplete price coverage")
    checks = 0
    for name,n in (("additional",12768),("defensive",4608)):
        extra = read(name)
        require(len(extra)==n,"Run count "+name)
        for x in extra:
            digest,code = x["sha256"],x["code"]
            require(labels[x["draw"],x["regime"]]==digest,"Unmatched path")
            k = digest,x["cost"]
            if code=="J18-P35":
                check(x,by[code][k])
                checks+=1
            else:
                require(k not in by[code],"Duplicate row")
                by[code][k]=x
    require(checks==96 and set(by)==set(LATEST),"Control count")
    for code,g in by.items():
        keys = {(d,c)for d,src in sources.items()if code in CODES or src==switch.__name__ for c in COSTS}
        require(g.keys()==keys,"Missing paths for "+code)
        for x in g.values():
            require(abs(1000+float(x["net"])-float(x["balance"]))<1e-5 and
                abs(float(x["net"])-float(x["first_net"])-float(x["second_net"]))<1e-5,"Money mismatch")
    return sources,by


def archive(code):
    src = META[code]
    h = [r for r in src.read("history")if r["code"]==code]
    def get(phase,cost="base"):
        if src is adaptive:
            r, = [t for t in h if t["phase"]==("stress" if cost=="stress" else phase)]
        else:
            r, = [t for t in h if t["phase"]==phase and t["cost"]==cost]
        return r
    b,s = get("base"),get("base","stress")
    require(b["sessions"]==s["sessions"]=="231","Not matched")
    gap, = [float(r["max_loss_pct"])for r in src.read("gaps/summary")
            if r["code"]==code and float(r["jump_pct"])==2]
    main, = [r for r in src.read("quotes/fixed") if r["code"]==code and r["scenario"]=="main"]
    delayed, = [r for r in src.read("quotes/historical-summary") if r["code"]==code and r["scenario"]=="jitter"]
    require(main["sessions"]=="15" and delayed["runs"]=="64","Quote coverage")
    return dict(history=float(b["net"]),history_dd=float(b["dd_pct"]),history_stress=float(s["net"]),
                stress_dd=float(s["dd_pct"]),july=float(get("late")["net"]),trades=int(b["trades"]),
                gap=gap,quote_main=float(main["net"]),quote_delay=float(delayed["median"]))


def summarize(code,g,ids):
    a,b = [[float(g[d,c]["net"]) for d in ids] for c in ("base","stress")]
    rows = [g[d,c]for d in ids for c in COSTS]
    return dict(code=code,paths=len(ids),standard=sum(x>0 for x in a),higher=sum(y>0 for y in b),
                both=sum(min(x,y)>0 for x,y in zip(a,b)),standard_median=round(median(a),6),
                higher_median=round(median(b),6),standard_mean=round(mean(a),6),
                higher_mean=round(mean(b),6),
                both_halves=sum(min(float(g[d,"base"][k])for k in ("first_net","second_net"))>0 for d in ids),
                max_dd=max(float(x["dd_pct"])for x in rows),worst_net=min(min(a),min(b)),
                max_flat=max(float(x["peak_flat"])for x in rows),
                double=sum(float(x["peak_flat"])>=2000 for x in rows),
                target=sum(float(x["peak_flat"])>=4000 for x in rows),
                stopout=sum(int(x["stopout"])for x in rows))


def main():
    sources,by = load_panel()
    h = {code:archive(code)for code in LATEST}
    detail,totals,regimes = [],[],[]
    for pool,codes in (("combined",CODES),("latest",LATEST)):
        ids = [k for k,v in sources.items()if pool=="combined" or v==switch.__name__]
        for code in codes:
            g = by[code]
            overall = summarize(code,g,ids)
            totals.append(dict(pool=pool,**overall,**h[code]))
            for label in REGIMES:
                subset = [d for d in ids if g[d,"base"]["regime"]==label]
                require(len(subset)*12==len(ids),"Condition weight")
                regimes.append(dict(pool=pool,regime=label,**summarize(code,g,subset)))
            for source in SOURCES:
                subset = [d for d in ids if sources[d]==source.__name__]
                if subset:
                    detail.append(dict(pool=pool,study=source.__name__,**summarize(code,g,subset)))
    # An extra paired comparison with the older defensive study. Only these
    # four policies span both sets. Its latest half overlaps the main panel.
    prior = {(t["draw"],t["regime"]):t["sha256"] for t in guard.read("prices")}
    require(len(set(prior.values()))==576 and not set(prior.values()).intersection(sources),
            "Defensive paths overlap earlier price fingerprints")
    latest = [k for k,v in sources.items()if v==switch.__name__]
    for code in guard.panel():
        older = {(prior[x["draw"],x["regime"]],x["cost"]):x for x in guard.read("results") if x["code"]==code}
        require(len(older)==1152,"Incomplete defensive data")
        g = {**by[code],**older}
        ids = list(prior.values())+latest
        totals.append(dict(pool="defensive",**summarize(code,g,ids),**h[code]))
        for label in REGIMES:
            subset = [d for d in ids if g[d,"base"]["regime"]==label]
            require(len(subset)==96,"Condition count")
            regimes.append(dict(pool="defensive",regime=label,**summarize(code,g,subset)))
        for name,keys in ((guard.__name__,list(prior.values())),(switch.__name__,latest)):
            detail.append(dict(pool="defensive",study=name,**summarize(code,g,keys)))
    totals.sort(key=lambda t:(t["pool"],-t["both"],-t["higher_median"]))
    save("comparison",totals)
    save("studies",detail)
    save("conditions",regimes)
    for t in totals:
        print(*[t[k] for k in ("pool","code","both","standard_median","higher_median","max_dd","history","gap","quote_delay")])


if __name__=="__main__":
    main()
