"""Controlled quote timing tests on recorded December MT5 bids and asks."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_frontier_quotes as q
from m1_stability import BASE,CODES,f,panel,prepare,run,save,stamp,require,DAY


def tape():
    m,quotes,days = q.source()
    candles,clock = q.build(m,quotes,days,range(len(days)),days,q.TICK_START)
    data = prepare(q.engine(candles,q.FINAL))
    return data,clock,days


def trial(ctx,code,**opts):
    data,clock,_ = ctx
    r,b = run(data,code,q.TICK_START,q.FINAL,clock=clock,**opts)
    require(r["sessions"]==15 and
            not any(t["opened"]//DAY in opts.get("omit",()) for t in b.ledger),"Quote sessions")
    for req in b.requests:
        check,transit = (opts["schedule"].by_label[req["minute"]] if "schedule" in opts
                         else (opts["pre"],opts["wire"]))
        require(req["send_ms"]==req["decision_ms"]+(opts["extra"] if req["refresh"] else check) and
                req["arrival_ms"]==req["send_ms"]+transit,"Changed timing")
    return r,b


def check(t,ref):
    require(all(t[k]==float(ref[k]) for k in ("trades","net","dd_pct","buys","sells")),
            "Prior quote control mismatch")


def main():
    ctx = tape()
    data,clock,days = ctx
    settings = q.prior.SETTINGS
    fixed,ledger,rows = [],[],[]
    refs = {(r["code"],r["scenario"]):r for r in f.pace.read("quotes/controls",f.DOC)}
    refs.update({(r["code"],r["phase"]):r for r in f.pace.read("exits/recheck",f.DOC)})
    for c in CODES:
        for phase in settings:
            opts = q.prior.settings(phase)
            r,b = trial(ctx,c,**opts)
            fixed.append(dict(phase=phase,**opts,**r))
            if (c,phase) in refs:
                check(r,refs[c,phase])
            if phase=="main":
                ledger.extend(dict(code=c,**dict(t,opened=stamp(t["opened"]),closed=stamp(t["closed"])))
                              for t in b.ledger)
    save("quotes",fixed)
    save("quote-trades",ledger)
    print("Fixed settings",len(fixed),flush=True)
    models = panel()
    for day in days:
        for c in models:
            r,b = trial(ctx,c,omit=(day//DAY,),**q.prior.settings("main"))
            rows.append(dict(test="omit",sample=stamp(day)[:10],**r))
    labels = {int(t):stamp(t) for t in data[0]["time"]}
    for draw,pairs in q.prior.schedules(data[0]["time"]):
        schedule = q.prior.Schedule(pairs,labels)
        for name,extra in (("jitter",0),("extra",150)):
            for c in models:
                r,b = trial(ctx,c,pre=150,wire=250,extra=extra,cost=1,schedule=schedule)
                rows.append(dict(test=name,sample=str(draw),**r))
    refs = {(r["code"],r["scenario"],r["sample"]):r for name in ("delay","omissions")
            for r in f.pace.read("quotes/"+name,f.DOC) if r["code"] in BASE}
    for name in ("delay","additional-delay"):
        for r in f.pace.read("exits/"+name,f.DOC):
            if r["code"] in BASE:
                refs[r["code"],"jitter",r["sample"]] = r
    count = len(refs)
    for r in rows:
        key = r["code"],r["test"],r["sample"]
        if key in refs:
            check(r,refs.pop(key))
    require(not refs and len(rows)==len(models)*143,"Missing timed account")
    save("timing",rows)
    print("Timing accounts",len(rows),"matched",count,flush=True)


if __name__=="__main__":
    main()
