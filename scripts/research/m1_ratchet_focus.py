"""Post-selection sensitivity checks. No effect on the original ranking."""
from statistics import median
import numpy as np

import m1_ratchet as a


def earlier():
    """Repeat the fixed and conditional comparisons on previously studied older dates."""
    import m1_execution_2025 as past
    from m1_quality import january,JAN
    old = past.history(np.load(past.CACHE,allow_pickle=False))[0]
    jan = january(a.s.old.risk.load_extension()[0])
    ref = {(r["code"],r["phase"]):r for r in a.read("candles",a.prior.DOC)}
    rows = []
    for phase,study,start,end in (("older",old,past.START,past.END),("jan",jan,JAN,a.EXT_START)):
        data,m = a.prepare(study),study.f.m
        strong = {int(m["time"][i]) for i in data["E4"][1]}
        for model in a.MODELS:
            for entry,trail,rule in (("E0","T0","all"),("E0","T4","strong"),
                                     ("E4","T4","all"),("E4","T5","all")):
                r,_ = a.raw(m,data,(model,entry,trail),start,end,
                            trail_minutes=strong if rule=="strong" else None)
                if trail=="T0":
                    a.require(abs(r["net_usd"]-float(ref[model,phase]["net_usd"]))<1e-5,
                              "Older baseline mismatch")
                rows.append(dict(model=model,entry_rule=entry,trail=trail,apply_to=rule,
                                 period=phase,first=a.stamp(start)[:10],end_exclusive=a.stamp(end)[:10],
                                 sessions=r["days"],trades=r["closed"],net=r["net_usd"],
                                 dd=r["equity_drawdown_pct"]))
    a.save("earlier",rows)


def run():
    earlier()
    bars,tape,coverage,_ = a.history()
    st = a.engine(bars,a.FINAL)
    quotes,clock = a.prepare(st),a.QuoteClock(tape)
    full = a.engine(a.s.old.risk.load_extension()[0],a.EXT_END)
    data,m = a.prepare(full),full.f.m
    days = np.unique(m["time"][m["time"]>=a.JULY]//a.DAY).tolist()
    rows,moves,omit = [],[],[]
    for model in a.MODELS:
        for entry,trail,group in (("E0","T4","strong"),("E0","T4","other"),
                                  ("E0","T5","strong"),("E0","T5","other")):
            case = (model,entry,trail)
            def allowed(ds):
                args,base = ds["E0"]
                which = ds["E4"][1]
                return {int(args[4]["time"][i]) for i in base if (i in which)==(group=="strong")}
            allow = allowed(data)
            common = dict(model=model,stop=trail,apply_to=group)
            runs = []
            for phase,opts in (*a.COSTS,("late",{})):
                r,b,_ = a.measure(m,data,case,phase,a.JULY if phase=="late" else a.EXT_START,
                                  a.EXT_END,log=True,trail_minutes=allow,**opts)
                a.require(all(t["opened"] in allow for t in b.changes),"Incorrectly activated stop")
                if phase=="base":
                    moves.extend(dict(**common,opened=a.stamp(t["opened"]),minute=a.stamp(t["minute"]),
                                      side=t["side"],old=t["previous"],new=t["new_sl"]) for t in b.changes)
                runs.append(r)
            base,wide,stress,late = runs
            starts = a.restarts(m,data,case,days,"late",trail_minutes=allow)
            tick = []
            for phase,opts in (("main",{}),("recheck",dict(extra=150)),("stress",dict(cost=2))):
                r,b,_ = a.measure(st.f.m,quotes,case,phase,a.TICK_START,a.FINAL,clock=clock,
                                  pre=150,wire=250,trail_minutes=allowed(quotes),**opts)
                tick.append(r)
            rows.append(dict(**common,net=base["net_usd"],dd=base["equity_drawdown_pct"],trades=base["closed"],
                             moved=base["moved"],stopped=base["stopped"],wide_net=wide["net_usd"],
                             stress_net=stress["net_usd"],late_net=late["net_usd"],
                             positive5=sum(t["net"]>0 for t in starts),total5=len(starts),
                             median5=median(t["net"] for t in starts),quote_net=tick[0]["net_usd"],
                             fills=tick[0]["closed"],recheck_net=tick[1]["net_usd"],
                             quote_stress=tick[2]["net_usd"]))
    for case in (("P11","E0","T0"),("P12","E0","T0"),("P11","E4","T4"),("P12","E4","T4"),
                 ("P11","E4","T5"),("P12","E4","T5")):
        args,plans = quotes[case[1]]
        for row in coverage:
            d = a.label(row["date"])//a.DAY
            keep = {i:p for i,p in plans.items() if st.f.m["time"][i]//a.DAY!=d}
            r,b = a.raw(st.f.m,{case[1]:(args,keep)},case,a.TICK_START,a.FINAL,
                        clock=clock,pre=150,wire=250)
            omit.append(dict(**a.tag(case),omitted=row["date"],net=r["net_usd"],trades=r["closed"]))
    a.save("conditional",rows)
    a.save("conditional-moves",moves)
    a.save("omit-quote-day",omit)


if __name__=="__main__":
    run()
