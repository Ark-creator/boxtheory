"""Replay 15 fixed MT5 gold quote days under paired request delays and date omissions."""
import argparse
from pathlib import Path
from statistics import median
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_climate_quotes import DOC as OLD, settings, SETTINGS
from m1_lab import DAY, ROOT, TICK_START, FINAL, engine, read, require, stamp
from m1_scenarios_quotes import build, source, save

DOC = ROOT/"docs/research/m1-robust-mt5-2026-12-27/quotes"
SEED = 20261229
COUNT = 64


def schedules(minutes):
    """Assign paired delays to every minute ahead of trading, independently of signals."""
    rng = np.random.default_rng(SEED)
    keys = list(map(int, minutes))
    require(len(keys)>0 and keys==sorted(set(keys)), "Expected ordered unique minutes")
    for draw in range(1, COUNT+1):
        check = rng.integers(50,301,size=len(keys)).tolist()
        transit = rng.integers(100,501,size=len(keys)).tolist()
        yield draw,dict(zip(keys,zip(check,transit)))


def simulate(ctx, code, **opts):
    from m1_robust import run
    m,data,clock,_ = ctx
    r,b = run(m,data,code,TICK_START,FINAL,clock=clock,**opts)
    trades,orders = b.ledger,b.requests
    fills = {q["minute"]:q for q in orders if q["status"]=="filled"}
    require(b.initial==1000 and b.leverage==500 and not b.active and
            len(trades)==len(fills)==r["trades"]==r["buys"]+r["sells"] and
            len(trades)==sum(q["status"]=="filled" for q in orders) and
            not any(q["status"]=="submitted" for q in orders) and r["sessions"]==15 and
            r["code"]==code and abs(sum(t["usd"] for t in trades)-r["net"])<1e-5 and
            abs(r["balance"]-1000-r["net"])<1e-5,"Account reconciliation")
    times = opts.get("schedule")
    if times:
        # A refresh freezes its replacement at the first check, then uses extra.
        for q in orders:
            pre,wire = times.by_label[q["minute"]]
            lag = opts["extra"] if q["refresh"] else pre
            require(q["send_ms"]-q["decision_ms"]==lag and
                    q["arrival_ms"]-q["send_ms"]==wire,"Unpaired delay")
    for t in trades:
        q = fills.pop(stamp(t["opened"]))
        require(t["opened"]//DAY==t["closed"]//DAY and t["opened"]//DAY not in opts.get("omit",())
                and 0<t["planned"]<=.02*t["basis"]+1e-6
                and abs(t["lots"]-q["lots"])<1e-7 and abs(t["entry"]-q["fill"])<1e-7
                and t["entry_ms"]==q["arrival_ms"],"Fill check")
    return r,b


class Schedule(dict):
    """Map minute timestamps to delays and look up the same pair by request label."""
    def __init__(self, pairs, labels):
        super().__init__(pairs)
        self.by_label = {label:self[t] for t,label in labels.items()}


def check(rows):
    original = {(r["code"],r["scenario"]):r for r in read("controls",OLD)
                if r["code"] in ("S06","P12")}
    original.update({("W6",r["phase"][7:]):r for r in read("restored",OLD.parent)
                     if r["code"]=="W6" and r["phase"].startswith("quotes_")})
    require(len(original)==18,"Control coverage")
    for r in rows:
        key = r["code"],r["scenario"]
        if key in original:
            ref = original.pop(key)
            require(all(abs(float(ref[k])-r[k])<1e-5 for k in
                        ("trades","buys","sells","net","dd_pct","partials")),f"Control changed {key}")
    require(not original,"Missing prior cases")


def controls(ctx):
    from m1_robust import CODES
    rows,ledger,requests,changed = [],[],[],[]
    for code in CODES:
        for scenario in SETTINGS:
            opts = settings(scenario)
            r,b = simulate(ctx,code,**opts)
            rows.append(dict(scenario=scenario,**opts,**r))
            if scenario=="main":
                requests.extend(dict(q,code=code) for q in b.requests)
                ledger.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                                   cut_at=stamp(t["cut_at"]) if t.get("cut_at") else None)
                              for t in b.ledger)
            if code in ("S06","P12","W6"):
                alt = "E0" if code=="W6" else "E3"
                other,_ = simulate(ctx,code,**opts,refresh=alt)
                changed.append(dict(scenario=scenario,refresh=alt,default_net=r["net"],
                                    change=round(other["net"]-r["net"],6),**other))
        print(code,rows[-len(SETTINGS)]["net"],flush=True)
    check(rows)
    for name,records in (("controls",rows),("trades",ledger),("requests",requests),("refresh",changed)):
        fields = dict.fromkeys(k for t in records for k in t)
        save(name,[fields|r for r in records],DOC)


def summarize(rows,codes):
    summary = []
    for scenario in ("jitter","extra","omit"):
        group = [r for r in rows if r["scenario"]==scenario]
        ref = {r["sample"]:r["net"] for r in group if r["code"]=="W6"}
        require(len(ref)==(15 if scenario=="omit" else COUNT),"Missing benchmark")
        for code in codes:
            records = [r for r in group if r["code"]==code]
            require(len(records)==len(ref) and {r["sample"] for r in records}==set(ref),
                    "Missing matched results")
            net = [r["net"] for r in records]
            delta = [round(r["net"]-ref[r["sample"]],6) for r in records]
            summary.append(dict(code=code,scenario=scenario,runs=len(net),
                positive=sum(x>0 for x in net),negative=sum(x<0 for x in net),flat=net.count(0),
                worst=min(net),median=round(median(net),6),best=max(net),
                worst_dd_pct=max(r["dd_pct"] for r in records),
                median_trades=median(r["trades"] for r in records),
                ahead_w6=sum(x>0 for x in delta),tied_w6=delta.count(0),
                behind_w6=sum(x<0 for x in delta),median_delta_w6=round(median(delta),6)))
    return summary


def sensitivity(ctx,follow=False):
    from m1_robust import focus
    codes = ("W6","B02","B18") if follow else tuple(dict.fromkeys(focus()))
    prefix = "additional-" if follow else ""
    m,_,_,days = ctx
    labels = {int(t):stamp(t) for t in m["time"]}
    omit,delay = [],[]
    for d in days:
        for code in codes:
            r,_ = simulate(ctx,code,**settings("main"),omit=(d//DAY,))
            omit.append(dict(scenario="omit",sample=stamp(d)[:10],**r))
    save(prefix+"omissions",omit,DOC)
    for draw,pairs in schedules(m["time"]):
        schedule = Schedule(pairs,labels)
        for name,extra in (("jitter",0),("extra",150)):
            for code in codes:
                r,_ = simulate(ctx,code,pre=150,wire=250,extra=extra,cost=1,schedule=schedule)
                delay.append(dict(scenario=name,sample=draw,**r))
        if draw%8==0:
            print("Paired schedules",draw,flush=True)
    table = summarize(omit+delay,codes)
    save(prefix+"delay",delay,DOC)
    save(prefix+"summary",table,DOC)
    for r in table:
        print(r,flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--part",choices=("controls","sensitivity","follow"))
    part = ap.parse_args().part
    from m1_robust import prepare
    m,quotes,days = source()
    candles,clock = build(m,quotes,days,range(len(days)),days,TICK_START)
    ctx = (*prepare(engine(candles,FINAL)),clock,days)
    if part not in ("sensitivity","follow"):
        controls(ctx)
    if part!="controls":
        sensitivity(ctx,part=="follow")


if __name__=="__main__":
    main()
