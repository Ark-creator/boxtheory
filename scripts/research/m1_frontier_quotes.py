"""Replay B02/B18 refinements on 15 archived MT5 sessions with common order delays."""
import argparse
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_robust_quotes as prior
from m1_lab import DAY, ROOT, TICK_START, FINAL, engine, read, require, stamp
from m1_scenarios_quotes import build, source, save

DOC = ROOT/"docs/research/m1-frontier-mt5-2026-12-27/quotes"
BASE = ("S06","P12","W6","B02","B18")


def simulate(ctx,code,**opts):
    from m1_frontier import run
    m,data,clock,_ = ctx
    r,b = run(m,data,code,TICK_START,FINAL,clock=clock,**opts)
    tr,requests = b.ledger,b.requests
    filled = {q["minute"]:q for q in requests if q["status"]=="filled"}
    require(r["sessions"]==15 and r["code"]==code and b.leverage==500 and b.initial==1000
            and not b.active and len(tr)==len(filled)==r["trades"]==r["buys"]+r["sells"]
            and sum(q["status"]=="filled" for q in requests)==len(tr)
            and not any(q["status"]=="submitted" for q in requests)
            and abs(sum(t["usd"] for t in tr)-r["net"])<1e-5
            and abs(1000+r["net"]-r["balance"])<1e-5,"Quote account discrepancy")
    for q in requests:
        delay = opts.get("schedule")
        pre,wire = delay.by_label[q["minute"]] if delay else (opts["pre"],opts["wire"])
        check = opts["extra"] if q["refresh"] else pre
        require(q["send_ms"]==q["decision_ms"]+check and q["arrival_ms"]==q["send_ms"]+wire,
                "Unmatched check or transmission time")
    for t in tr:
        q = filled.pop(stamp(t["opened"]))
        require(t["opened"]//DAY==t["closed"]//DAY and t["opened"]//DAY not in opts.get("omit",())
                and abs(t["entry"]-q["fill"])<1e-7 and abs(t["lots"]-q["lots"])<1e-7
                and t["entry_ms"]==q["arrival_ms"] and 0<t["planned"]<=.02*t["basis"]+1e-6,
                "Trade differs from filled request")
    return r,b


def verify(name,rows,n):
    """Match every baseline schedule to the earlier study, including two follow-ups."""
    def key(r):
        return r["code"],r["scenario"],str(r.get("sample",""))
    files = (name,) if name=="controls" else (name,"additional-"+name)
    refs = {key(r):r for f in files for r in read(f,prior.DOC) if r["code"] in BASE}
    require(len(refs)==len(BASE)*n,"Missing archived controls")
    for r in rows:
        if r["code"] in BASE:
            old = refs.pop(key(r))
            require(all(abs(float(old[k])-r[k])<1e-5 for k in
                        ("trades","buys","sells","net","dd_pct","partials","pullbacks")),
                    f"Changed archived result {key(r)}")
    require(not refs,"Missing replays")


def controls(ctx):
    from m1_frontier import CODES
    controls,ledger,orders = [],[],[]
    for code in CODES:
        for name in prior.SETTINGS:
            o = prior.settings(name)
            r,b = simulate(ctx,code,**o)
            controls.append(dict(scenario=name,**o,**r))
            if name=="main":
                orders.extend(dict(q,code=code) for q in b.requests)
                ledger.extend(dict(t,code=code,opened=stamp(t["opened"]),closed=stamp(t["closed"]),
                                   cut_at=stamp(t["cut_at"]) if t.get("cut_at") else None)
                              for t in b.ledger)
                print(code,r["net"],flush=True)
    verify("controls",controls,len(prior.SETTINGS))
    for name,rows in (("controls",controls),("trades",ledger),("requests",orders)):
        fields = dict.fromkeys(k for x in rows for k in x)
        save(name,[fields|r for r in rows],DOC)


def summarize(rows,codes):
    out = prior.summarize(rows,codes)
    index = {(r["code"],r["scenario"],r["sample"]):r for r in rows}
    require(len(index)==len(rows),"Duplicate outcome")
    for row in out:
        for base in ("B02","B18"):
            pairs = [(v,index[base,s,i]) for (code,s,i),v in index.items()
                     if s==row["scenario"] and code==row["code"]]
            deltas = [round(x["net"]-y["net"],6) for x,y in pairs]
            tag = base.lower()
            row["ahead_"+tag] = sum(v>0 for v in deltas)
            row["tied_"+tag] = deltas.count(0)
            row["behind_"+tag] = sum(v<0 for v in deltas)
            row["median_delta_"+tag] = round(median(deltas),6)
            row["lower_dd_"+tag] = sum(x["dd_pct"]<y["dd_pct"] for x,y in pairs)
            row["joint_"+tag] = sum(x["net"]>y["net"] and x["dd_pct"]<y["dd_pct"] for x,y in pairs)
    return out


def refresh(ctx,codes,prefix):
    refs = {(r["code"],r["scenario"]):r for r in read("controls",DOC)}
    rows = []
    for code in codes:
        for name in prior.SETTINGS:
            ref = refs[code,name]
            for policy in ("E0","E3"):
                r,b = simulate(ctx,code,refresh=policy,**prior.settings(name))
                require(b.policy==policy,"Unexpected refresh setting")
                rows.append(dict(scenario=name,refresh=policy,default_net=float(ref["net"]),
                                 change=round(r["net"]-float(ref["net"]),6),**r))
            require(any(abs(x["change"])<1e-6 for x in rows[-2:]),"Unmatched default refresh")
    save(prefix+"refresh",rows,DOC)


def sensitivity(ctx,additional=False):
    from m1_frontier import focus
    prefix = "additional-" if additional else ""
    codes = ("U01","T01") if additional else tuple(dict.fromkeys(focus()))
    require(additional or set(BASE)<=set(codes),"Missing focus anchor")
    refresh(ctx,codes,prefix)
    m,_,_,days = ctx
    omit,delay = [],[]
    for d in days:
        for code in codes:
            r,_ = simulate(ctx,code,**prior.settings("main"),omit=(d//DAY,))
            omit.append(dict(scenario="omit",sample=stamp(d)[:10],**r))
    save(prefix+"omissions",omit,DOC)
    labels = {int(t):stamp(t) for t in m["time"]}
    for draw,pairs in prior.schedules(m["time"]):
        schedule = prior.Schedule(pairs,labels)
        for name,extra in (("jitter",0),("extra",150)):
            for code in codes:
                r,_ = simulate(ctx,code,pre=150,wire=250,extra=extra,cost=1,schedule=schedule)
                delay.append(dict(scenario=name,sample=draw,**r))
        if draw%8==0:
            print("Paired schedules",draw,flush=True)
    save(prefix+"delay",delay,DOC)
    # Reuse the same audited controls for the exploratory notional-limit checks.
    if additional:
        for filename,group in (("omissions",omit),("delay",delay)):
            for r in read(filename,DOC):
                if r["code"] in BASE:
                    sample = r["sample"] if filename=="omissions" else int(r["sample"])
                    group.append(dict(r,sample=sample,**{k:float(r[k]) for k in
                        ("trades","buys","sells","net","dd_pct","partials","pullbacks")}))
    verify("omissions",omit,15)
    verify("delay",delay,2*prior.COUNT)
    table = summarize(omit+delay,(*BASE,*codes) if additional else codes)
    table = [r for r in table if r["code"] in codes]
    save(prefix+"summary",table,DOC)
    for r in table:
        print(r["code"],r["scenario"],r["positive"],r["median"],flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--part",choices=("controls","sensitivity","additional"))
    part = ap.parse_args().part
    from m1_frontier import prepare
    m,quotes,days = source()
    candles,clock = build(m,quotes,days,range(len(days)),days,TICK_START)
    ctx = (*prepare(engine(candles,FINAL)),clock,days)
    if part in (None,"controls"):
        controls(ctx)
    if part in (None,"sensitivity"):
        sensitivity(ctx)
    if part in (None,"additional"):
        sensitivity(ctx,True)


if __name__=="__main__":
    main()
