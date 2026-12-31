"""Compare climate rules on recorded MT5 quotes and 16 paired day-block scenarios."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_lab import DAY, FINAL, ROOT, TICK_START, engine, read, require, stamp
from m1_scenarios_quotes import SESSIONS, DOC as PREVIOUS, build, draws as older_draws, source
from m1_pace import DOC as PACE, save

DOC = ROOT/"docs/research/m1-climate-mt5-2026-12-27/quotes"
SEED = 20261228
FOCUS = ("S06", "P12", "V6", "V7", "P12E3")
SETTINGS = {
    "main": (150,250,0,1),
    "fast": (50,250,0,1),
    "slow": (300,250,0,1),
    "stress": (150,250,0,2),
    "recheck": (150,250,150,1),
    "instant": (0,0,0,1),
}
PATH_TESTS = {21: ("main",), 42: ("main","fast","slow","stress")}


def draws(days):
    """Randomly sample source days with replacement, matching the broker weekday."""
    rng = np.random.default_rng(SEED)
    old = {tuple(picks) for _,picks in older_draws(days)}
    seen = set()
    for block in (1,3):
        for j in range(8):
            picks = []
            while len(picks)<len(SESSIONS):
                remaining = len(SESSIONS)-len(picks)
                for size in range(min(block,remaining),0,-1):
                    eligible = [start for start in range(len(days)-size+1)
                                if all((days[start+k]-SESSIONS[len(picks)+k])%(7*DAY)==0
                                       for k in range(size))]
                    if eligible:
                        i = int(rng.choice(eligible))
                        picks.extend(range(i,i+size))
                        break
                else:
                    raise ValueError("Source has no matching weekday")
            require(tuple(picks) not in seen|old, "Repeated previous schedule")
            seen.add(tuple(picks))
            yield f"D{block}-{j+1:02d}", picks


def settings(name):
    pre, wire, extra, cost = SETTINGS[name]
    return dict(pre=pre,wire=wire,extra=extra,cost=cost)


def simulate(name, m, data, clock, start, end, code, scenario):
    from m1_climate import run
    opts = settings(scenario)
    row,b = run(m,data,code,start,end,clock=clock,**opts)
    trades = b.ledger
    fills = {x["minute"]:x for x in b.requests if x["status"]=="filled"}
    require(b.initial==1000 and b.leverage==500 and not b.active and
            len(trades)==len(fills)==row["trades"]==row["buys"]+row["sells"] and
            len(trades)==sum(q["status"]=="filled" for q in b.requests) and
            not any(q["status"]=="submitted" for q in b.requests) and
            abs(sum(t["usd"] for t in trades)-row["net"])<1e-5 and
            abs(row["balance"]-1000-row["net"])<1e-5, "Account reconciliation")
    for t in trades:
        request = fills.pop(stamp(t["opened"]))
        net = t["partial_usd"]+(t["lots"]-t["partial_lots"])*(
            t["side"]*(t["exit"]-t["entry"])-b.fee)
        require(t["opened"]//DAY==t["closed"]//DAY and 0<=t["partial_lots"]<t["lots"] and
                abs(net-t["usd"])<1e-6 and 0<t["planned"]<=.02*t["basis"]+1e-6 and
                abs(t["lots"]-request["lots"])<1e-7 and
                abs(t["entry"]-request["fill"])<1e-7 and
                t["entry_ms"]==request["arrival_ms"], "Fill reconciliation")
    return dict(path=name,scenario=scenario,**opts,**row), b


def verify(rows):
    """Archived S06/P12 controls for all six checks and two P12/E3 cases."""
    ref = {}
    for r in read("ticks",PACE):
        if r["phase"] in ("all","second","stress") and r["code"] in ("S06","P12"):
            key = (r["code"],int(r["check_ms"]),int(r["wire_ms"]),int(r["recheck_ms"]),int(r["cost"]))
            ref[key] = int(r["closed"]),float(r["net_usd"]),float(r["equity_drawdown_pct"])
    for r in read("controls",PREVIOUS):
        if (r["code"],r["policy"])==("P12","E3"):
            ref["P12E3",150,250,0,int(r["cost"])] = (int(r["trades"]),float(r["net_usd"]),
                                                    float(r["max_dd_pct"]))
    count = 0
    for r in rows:
        key = (r["code"],r["pre"],r["wire"],r["extra"],r["cost"])
        if key in ref:
            trades,net,dd = ref[key]
            require(trades==r["trades"] and abs(net-r["net"])<1e-5 and
                    abs(dd-r["dd_pct"])<1e-5, f"Changed control {key}")
            count += 1
    require(count==14, "Missing prior controls")


def save_log(name, records):
    """Support optional partial-exit annotations without changing the book."""
    fields = dict.fromkeys(k for t in records for k in t)
    save(name,[fields|t for t in records],DOC)


def original(m,quotes,days):
    from m1_climate import CODES, prepare
    candles,clock = build(m,quotes,days,range(len(days)),days,TICK_START)
    mm,data = prepare(engine(candles,FINAL))
    runs,requests,ledger = [],[],[]
    for code in CODES:
        for scenario in SETTINGS:
            row,b = simulate("archive",mm,data,clock,TICK_START,FINAL,code,scenario)
            require(row["sessions"]==15,"Incomplete control")
            runs.append(row)
            if scenario=="main":
                requests.extend(dict(t,code=code) for t in b.requests)
                ledger.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]))
                              for t in b.ledger)
                print(code,row["trades"],row["net"],flush=True)
    verify(runs)
    save("controls",runs,DOC)
    save_log("requests",requests)
    save_log("trades",ledger)


def simulated(m,quotes,days,name,picks):
    from m1_climate import prepare
    candles,clock = build(m,quotes,days,picks,SESSIONS,FINAL)
    rows = []
    first = {}
    for horizon, scenarios in PATH_TESTS.items():
        stop = SESSIONS[horizon-1]+DAY
        # Build each horizon independently, checking prefix equality below.
        mm,data = prepare(engine(candles,stop))
        for scenario in scenarios:
            for code in FOCUS:
                row,b = simulate(name,mm,data,clock,SESSIONS[0],stop,code,scenario)
                require(row["sessions"]==horizon,"Missing session")
                rows.append(row)
                if scenario=="main":
                    prefix = [(t["opened"],t["side"],t["entry"],t["closed"],t["lots"],t["usd"])
                              for t in b.ledger if t["closed"]<SESSIONS[21]]
                    if horizon==21:
                        first[code] = prefix
                    else:
                        require(first[code]==prefix,"Changed earlier ledger")
    return rows


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["code"],row["sessions"],row["scenario"]].append(row)
    output = []
    for n,scenarios in PATH_TESTS.items():
        for scenario in scenarios:
            for code in FOCUS:
                group = groups[code,n,scenario]
                require(len(group)==len({r["path"] for r in group})==16,"Path mismatch")
                values = [r["balance"] for r in group]
                output.append(dict(code=code,sessions=n,scenario=scenario,**settings(scenario),
                    paths=len(values),positive=sum(v>1000 for v in values),flat=values.count(1000),
                    negative=sum(v<1000 for v in values),worst=min(values),
                    median=round(median(values),6),best=max(values),
                    worst_dd_pct=max(r["dd_pct"] for r in group),
                    median_trades=median(r["trades"] for r in group),
                    touched_4x=sum(r["peak_closed"]>=4000 for r in group),
                    flat_4x=sum(r["peak_flat"]>=4000 for r in group),
                    finished_4x=sum(v>=4000 for v in values)))
    require(16*len(output)==len(rows),"Unexpected paths")
    return output


def paired(rows):
    """Compare each full strategy to the same paths under a simpler benchmark."""
    results = []
    for code,base in (("V6","S06"),("V7","P12"),("V7","P12E3")):
        for horizon,tests in PATH_TESTS.items():
            prior = {(r["path"],r["scenario"]):r["balance"] for r in rows
                     if r["sessions"]==horizon and r["code"]==base}
            current = {(r["path"],r["scenario"]):r["balance"] for r in rows
                       if r["sessions"]==horizon and r["code"]==code}
            require(set(prior)==set(current) and len(prior)==16*len(tests),"Mismatched pairs")
            for test in tests:
                delta = [round(v-prior[k],6) for k,v in current.items() if k[1]==test]
                require(len(delta)==16,"Missing paired paths")
                results.append(dict(code=code,parent=base,sessions=horizon,scenario=test,
                    ahead=sum(x>0 for x in delta),behind=sum(x<0 for x in delta),
                    tied=delta.count(0),median_difference=round(median(delta),6)))
    return results


def main():
    m,quotes,days = source()
    original(m,quotes,days)
    schedule,rows = [],[]
    for name,picks in draws(days):
        schedule.extend(dict(path=name,session=i+1,date=stamp(dest)[:10],source_date=stamp(days[j])[:10])
                        for i,(dest,j) in enumerate(zip(SESSIONS,picks,strict=True)))
        rows.extend(simulated(m,quotes,days,name,picks))
        print(name,len(rows),flush=True)
    save("schedule",schedule,DOC)
    save("paths",rows,DOC)
    save("summary",summarize(rows),DOC)
    save("paired",paired(rows),DOC)


if __name__=="__main__":
    main()
