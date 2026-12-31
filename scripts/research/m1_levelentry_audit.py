"""Account checks, attribution by broker hour and trade, and a separate session shock replay."""
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

from m1_levelentry import BENCH, NEW, parent, read, save, require
from m1_levelentry_hours import BLOCKS, MODELS, restrict, save as save_hours
import m1_levelentry as model


def score():
    hist = {(r["model"],r["phase"],r["cost"]):r for r in read("history")}
    sim = {r["model"]:r for r in read("summary") if r["regime"]==r["design"]=="All"}
    quotes = {(r["model"],r["scenario"]):r for r in read("quotes/summary")}
    gaps = {r["code"].split("-")[0]:float(r["max_loss_pct"]) for r in read("gaps/summary")
            if float(r["jump_pct"])==2.}
    prices = {r["sha256"] for r in read("prices") if int(r["decision_sessions"])==42}
    paths = read("results")
    by_key = {(t["model"],t["cost"],t["sha256"]):t for t in paths}
    require(len(prices)==576 and len(paths)==len(by_key)==10368, "Unexpected price coverage")
    for name in (*BENCH,*NEW):
        wins = halves = 0
        for price in prices:
            pair = [by_key[name,c,price] for c in ("base","stress")]
            wins += min(float(t["net"]) for t in pair)>0
            halves += min(float(t[k]) for t in pair for k in ("first_net","second_net"))>0
            for r in pair:
                require(abs(1000+float(r["net"])-float(r["balance"]))<.000001 and
                        abs(float(r["net"])-float(r["first_net"])-float(r["second_net"]))<.000001,
                        "Account or half-period mismatch")
        require(wins==int(sim[name]["both_costs"]) and halves==int(sim[name]["halves_both_costs"]),
                "Incorrect paired counts")
    checks = []
    for name in NEW:
        base = parent(name)
        def nets(k, phase):
            return [float(hist[k,phase,c]["net"]) for c in ("base","stress")]
        def improves(phase):
            return all(a>max(b,0) for a,b in zip(nets(name,phase),nets(base,phase)))
        s = sim[name]
        tests = dict(full_profit=improves("base"), july_profit=improves("late"),
            older_nonnegative=min(nets(name,"older"))>=0,
            historical_dd=float(hist[name,"base","base"]["dd_pct"])<=float(hist[base,"base","base"]["dd_pct"]),
            both_costs=int(s["both_costs"])>int(sim[base]["both_costs"]),
            both_medians=min(float(s[k]) for k in ("median","high_median"))>0,
            simulated_dd=float(s["worst_dd"])<=float(sim[base]["worst_dd"]),
            recorded_quotes=min(float(quotes[name,k]["median"]) for k in ("jitter","jitter_stress"))>0,
            adverse_gap=gaps[name]<=10.)
        checks.append(dict(model=name,parent=base,**tests,passed=sum(tests.values()),total=len(tests),
                           passed_all=all(tests.values())))
    save("checks",checks)
    return hist


def trades(hist):
    groups = defaultdict(dict)
    sessions, effects = [], []
    for t in read("trades"):
        name = t["code"].split("-")[0]
        part = groups[name,t["phase"],t["cost"]]
        key = (t["opened"],t["side"],t["entry"])
        require(key not in part, "Repeated entry")
        require(abs(float(t["usd"])-float(t["lots"])*(int(t["side"])*(float(t["exit"])-float(t["entry"]))-
                (.07 if t["cost"]=="base" else .14)))<1.e-6, "Incorrect cash")
        hour = int(t["opened"][11:13])
        lo,hi = map(int,t["session"].split("-"))
        require(lo<=hour<hi and t["session"] in BLOCKS, "Session label")
        part[key] = float(t["usd"])
    def amount(x):
        return round(sum(x),6)
    for key,r in hist.items():
        name,phase,cost = key
        a = groups[key]
        require(len(a)==int(r["trades"]) and abs(amount(a.values())-float(r["net"]))<1.e-5, "Ledger mismatch")
        tag = dict(model=name, phase=phase, cost=cost)
        for block in BLOCKS:
            lo,hi = map(int,block.split("-"))
            sub = {k:v for k,v in a.items() if lo<=int(k[0][11:13])<hi}
            sessions.append(dict(**tag,session=block,trades=len(sub),net=amount(sub.values()),
                              buys=sum(k[1]=="1" for k in sub),wins=sum(v>0 for v in sub.values())))
        if name in BENCH:
            continue
        b = groups[parent(name),phase,cost]
        same = a.keys()&b.keys()
        new,miss = a.keys()-same,b.keys()-same
        parts = dict(avoided_loss=amount(-b[k] for k in miss if b[k]<0),
                     missed_profit=amount(b[k] for k in miss if b[k]>0),
                     added_net=amount(a[k] for k in new),shared_change=amount(a[k]-b[k] for k in same))
        delta = amount(a.values())-amount(b.values())
        require(abs(parts["avoided_loss"]-parts["missed_profit"]+parts["added_net"]+
                    parts["shared_change"]-delta)<1.e-5,"Unreconciled trade changes")
        effects.append(dict(**tag,parent=parent(name),shared=len(same),removed=len(miss),added=len(new),
                            **parts,delta=round(delta,6)))
    save("sessions",sessions)
    save("effects",effects)


def gap_hours():
    from m1_ueadaptive_gaps import gap, summarize
    class Observed(gap.Observe,model.Book):
        pass
    series = model.prepare(gap.engine(gap.load_extension()[0], gap.EXT_END))
    rows = []
    for r in read("hours/history"):
        if r["phase"]!= "base" or r["cost"]!="base":
            continue
        a,b = model.run(*restrict(series,r["skip"]),r["code"],gap.EXT_START,gap.EXT_END,book_type=Observed)
        require(all(abs(float(r[k])-a[k])<1e-6 for k in ("net","dd_pct","trades","peak_gross")),"Session mismatch")
        gap.verify(b.ledger,b.snapshots,b.exit_index)
        for q in gap.BPS:
            result,_,_ = summarize(r["code"],q,b.snapshots.values(),len(b.ledger))
            rows.append(dict(skip=r["skip"],model=r["model"],**result))
    require(len(rows)==len(MODELS)*len(BLOCKS)*3,"Incomplete gaps")
    save_hours("gaps",rows)


if __name__=="__main__":
    trades(score())
    gap_hours()
    for r in read("checks"):
        print(r["model"],r["passed"],"of",r["total"])
