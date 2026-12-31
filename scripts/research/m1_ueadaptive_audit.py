"""Check the decision rules fixed in PLAN.md against the materialized accounts."""
from pathlib import Path
from statistics import mean, median
from collections import defaultdict
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_ueadaptive import BENCH, NEW, SWITCH, read, require, save


def check():
    hist = {(r["model"],r["phase"],r["cost"]):r for r in read("history")}
    sim = {r["model"]:r for r in read("summary") if r["regime"]==r["design"]=="All"}
    quotes = {(r["model"],r["scenario"]):r for r in read("quotes/summary")}
    gaps = {r["code"].split("-")[0]:float(r["max_loss_pct"]) for r in read("gaps/summary")
            if float(r["jump_pct"])==2.}
    prices = {r["sha256"]:r for r in read("prices")}
    paths = read("results")
    require(len(prices)==576 and all(int(r["decision_sessions"])==42 for r in prices.values()),
            "Incomplete path")
    require(len(paths)==5760==len({(t["model"],t["cost"],t["sha256"]) for t in paths})
            and all(t["sha256"] in prices for t in paths), "Incomplete group")
    by_key = {(t["model"],t["cost"],t["sha256"]):t for t in paths}
    for name in (*BENCH,*NEW):
        wins = 0
        for price in prices:
            pair = [by_key[name,c,price] for c in ("base","stress")]
            wins += min(float(t["net"]) for t in pair)>0
            for r in pair:
                require(abs(1000+float(r["net"])-float(r["balance"]))<.000001 and
                        abs(float(r["net"])-float(r["first_net"])-float(r["second_net"]))<.000001,
                        "Account or half-period mismatch")
        require(wins==int(sim[name]["both_costs"]), "Win count mismatch")
    checks = []
    for name in NEW:
        def nets(model, phase):
            return [float(hist[model,phase,c]["net"]) for c in ("base","stress")]
        s = sim[name]
        tests = dict(
            full_profit=all(a>b for a,b in zip(nets(name,"base"),nets("E03Q","base"))),
            july_profit=all(a>b for a,b in zip(nets(name,"late"),nets("E03Q","late"))),
            older_nonnegative=min(nets(name,"older"))>=0,
            historical_dd=float(hist[name,"base","base"]["dd_pct"])<=float(hist["E03Q","base","base"]["dd_pct"]),
            both_costs=int(s["both_costs"])>=int(sim["E03Q"]["both_costs"]),
            both_medians=min(float(s[k]) for k in ("median","high_median"))>0,
            simulated_dd=float(s["worst_dd"])<=float(sim["E03Q"]["worst_dd"]),
            recorded_quotes=min(float(quotes[name,k]["median"]) for k in ("jitter","jitter_stress"))>0,
            adverse_gap=gaps[name]<=10.)
        checks.append(dict(model=name,**tests,passed=sum(tests.values()),total=len(tests),passed_all=all(tests.values())))
    save("checks",checks)
    return hist


def selection(hist):
    # Evaluate pre-trade price conditions independently of the adaptive book's past gains.
    # Use the same fixed-exit U04 trades for both groups and normalize the payoff by planned loss.
    ledgers = defaultdict(list)
    for t in read("trades"):
        name = t["code"].split("-")[0]
        ledgers[name,t["phase"],t["cost"]].append(t)
        if name in SWITCH and t["route"]=="attack":
            require(t["opportunity"]=="True" and float(t["drawdown"])<.02 and
                    t["trail_eligible"]=="False", "Invalid attack")
        require(abs(float(t["usd"])-float(t["lots"])*(int(t["side"])*(float(t["exit"])-float(t["entry"]))-
                (.07 if t["cost"]=="base" else .14)))<1.e-6, "Incorrect cash")
    rows = []
    for key,r in hist.items():
        tr = ledgers[key]
        require(len(tr)==int(r["trades"]) and abs(sum(float(t["usd"]) for t in tr)-float(r["net"]))<1.e-5,
                "Ledger mismatch")
        if key[0]!="U04":
            continue
        for group in ("True","False"):
            vals = [float(t["usd"])/float(t["planned"]) for t in tr if t["opportunity"]==group]
            rows.append(dict(phase=key[1],cost=key[2],flagged=group,trades=len(vals),
                             wins=sum(x>0 for x in vals),mean_profit_per_dollar_at_risk=round(mean(vals),6),
                             median_profit_per_dollar_at_risk=round(median(vals),6)))
    save("signal-check",rows)


if __name__=="__main__":
    selection(check())
    for r in read("checks"):
        print(r["model"],r["passed"],"of",r["total"])
