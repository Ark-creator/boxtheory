"""Supplementary timing sensitivity. Never used for picking an entry rule."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_dispatch as d
from m1_dispatch_rules import DispatchBook


class VariableClockBook(DispatchBook):
    def select(self,minute,*args):
        self.pre,self.transport = self.delays[minute]
        return super().select(minute,*args)


def variable(study,clock,data,cases,draws=100):
    # Each minute receives a timing pair in advance. All cases share the
    # schedule, including minutes when one or more cases never place an order.
    m = study.f.m
    rng = np.random.default_rng(20261226)
    minutes = sorted(int(m["time"][i]) for i in data["S06"]["L21"][1]
                     if d.TICK_START<=m["time"][i]<d.FINAL)
    results = []
    for n in range(draws):
        schedule = {t:d.GRID[j] for t,j in zip(minutes,rng.integers(0,len(d.GRID),size=len(minutes)))}
        for code,policy in cases:
            c,plan,hot,strong,atr = data[code]["L21"]
            b = VariableClockBook(c,d.S06,hot,strong,atr,clock=clock,policy=policy)
            b.delays = schedule
            r = d.s.replay(b,m,plan,d.TICK_START,d.FINAL,ticks=clock.tape)
            d.require(len(b.ledger)==sum(t["status"]=="filled" for t in b.requests),
                      "Variable timing settlement failed")
            results.append(dict(code=code,policy=policy,draw=n,closed=r["closed"],
                                net=r["net_usd"],dd_pct=r["equity_drawdown_pct"]))
    d.save("variable-delays",results)


def run():
    bars,tape,coverage,_ = d.history()
    study,clock = d.engine(bars,d.FINAL),d.QuoteClock(tape)
    data,m = d.markets(study),study.f.m
    # Include two exploratory cases only after inspection of the full timing grid.
    cases = [("S06","E0"),(d.chosen(),"E2"),("S06","E3"),("F02","E3")]
    dates = [t["date"] for t in coverage]
    windows,omitted = [],[]
    for code,policy in cases:
        for n in (5,10):
            for i in range(len(dates)-n+1):
                a,z = dates[i],dates[i+n-1]
                r,_ = d.quote_trial(data[code],m,clock,code,policy,"restart",d.label(a),
                                    d.label(z)+d.DAY,*d.MAIN)
                d.require(r["days"]==n,"Missing date")
                windows.append(dict(code=code,policy=policy,sessions=n,first=a,last=z,
                                    closed=r["closed"],end_usd=r["balance"],dd_pct=r["equity_drawdown_pct"]))
        c,plan,hot,strong,atr = data[code]["L21"]
        for day in dates:
            keep = {i:p for i,p in plan.items() if m["time"][i]//d.DAY!=d.label(day)//d.DAY}
            r,_ = d.quote_trial({"L21":(c,keep,hot,strong,atr)},m,clock,code,policy,"omit",
                                d.TICK_START,d.FINAL,*d.MAIN)
            omitted.append(dict(code=code,policy=policy,omitted=day,net=r["net_usd"],closed=r["closed"]))
    d.save("quote-windows",windows)
    d.save("day-omissions",omitted)
    variable(study,clock,data,cases)


if __name__=="__main__":
    run()
