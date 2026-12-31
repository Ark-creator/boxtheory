"""Independent, offline switch tests of W6 on the existing MT5 gold simulator."""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_climate as prior
from m1_climate_restore import restore
from m1_climate import pace, require, DAY, fraction, ClimateBook, account

DOC = pace.ROOT/"docs/research/m1-robust-mt5-2026-12-27"
CODES = ("S06","P12","W6",*(f"B{i:02d}" for i in range(1,31)))
NAMES = {1:"Skip extremes",2:"EMA pullbacks",4:"Volatility sizing",
         8:"Partial exits",16:"Execution filter"}
EPS = 1e-7


def save(name,rows):
    pace.save(name,rows,DOC)


def mask(code):
    require(code in CODES,"Unknown strategy")
    if code.startswith("B"):
        return int(code[1:])
    return 31 if code=="W6" else 0


def focus():
    picks = [r["code"] for r in pace.read("selection",DOC) if r["selected"]=="True"]
    require(len(picks)==1 and picks[0] in CODES[3:],"Run selection first")
    return (*CODES[:3],picks[0])


def prepare(study):
    m,orig = prior.prepare(study)
    ext,w6,meta = restore(m,orig)["V6"]
    args,base,_ = orig["S06"]
    gated = orig["V1"][1]
    added = {i:p for i,p in w6.items() if i not in gated}
    require(not (base.keys() & added.keys()) and
            all(p.period==21 and meta[int(m["time"][i])].regime=="trend"
                for i,p in added.items()),"Unexpected added entries")
    streams = {0:base,1:gated,2:base|added,3:w6}
    return m,{c:(ext if mask(c)&2 else args,streams[mask(c)&3],meta) for c in CODES}


class RobustBook(ClimateBook):
    def __init__(self,code,info,*args,schedule=None,refresh=None,**opts):
        self.bits = mask(code)
        # In the original engine V6 selects the additional price checks and
        # E3 refresh policy. The partial and sizing flags are independent here.
        key = "P12" if code=="P12" else "V6" if self.bits&16 else "S06"
        super().__init__(key,info,*args,**opts)
        self.partial = bool(self.bits&8)
        self.schedule = schedule
        if refresh is not None:
            require(refresh in ("E0","E3"),"Unknown refresh")
            self.policy = refresh

    def budget(self,minute):
        tier = pace.PaceBook.budget(self,minute)
        return tier*fraction(self.info[minute]) if self.bits&4 else tier

    def select(self,minute,*args,**opts):
        if self.schedule is not None:
            self.pre,self.transport = self.schedule[minute]
            require(self.pre>=0 and self.transport>=0,"Timing range")
        return super().select(minute,*args,**opts)

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        t["kind"] = "pullback" if t["period"]==21 else "original"


def run(m,data,code,start,end,*,clock=None,spread=.22,omit=(),**opts):
    args,plans,meta = data[code]
    if omit:
        plans = {i:p for i,p in plans.items() if int(m["time"][i])//DAY not in omit}
    b = RobustBook(code,meta,*args,clock=clock,**opts)
    r = pace.s.replay(b,m,plans,start,end,spread=spread,ticks=clock.tape if clock else None)
    lo,hi = np.searchsorted(m["time"],[start,end])
    tr = b.ledger
    curve,high,hit = account(tr,np.unique(m["time"][lo:hi]//DAY))
    require(b.initial==1000 and b.leverage==500 and not b.active and b.peak_open<=10 and
            len({t["opened"] for t in tr})==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            abs(curve[-1]-b.balance)<EPS and b.closed_peak+EPS>=high and
            sum(t["partial_lots"]>0 for t in tr)==b.partials==len(b.cuts) and
            (b.partial or not b.partials),"Account mismatch")
    require(all(t["opened"]//DAY==t["closed"]//DAY and t["closed"]-t["opened"]<=3600 and
                t["context"]!="opposite" and t["portfolio_pct"]<=3+EPS and
                t["projected_day_pct"]>=-3-EPS and 0<t["tier"]<=2 and
                0<t["planned"]<=t["tier"]*t["basis"]/100+EPS and
                (not b.bits&1 or t["regime"]!="extreme") and
                (b.bits&2 or t["kind"]=="original") and
                abs(t["lots"]-t["remaining"]-t["partial_lots"])<EPS and
                abs(t["usd"]-t["partial_usd"]-t["remaining"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<EPS
                for t in tr),"Position mismatch")
    gates = ("expensive","unstable")
    filtered = sum(b.skips[k] for k in gates)
    if clock:
        filtered += sum(t["gate"] in gates for t in b.trace)
        require(sum(q["status"]=="filled" for q in b.requests)==len(tr)
                and all(q["status"]!="submitted" for q in b.requests),"Unsettled orders")
    return dict(code=code,sessions=r["days"],trades=len(tr),buys=r["buy"]["n"],sells=r["sell"]["n"],
                balance=r["balance"],net=r["net_usd"],dd_pct=r["equity_drawdown_pct"],
                peak_closed=round(b.closed_peak,6),peak_flat=round(high,6),partials=b.partials,
                filtered=filtered,first_hit_day=hit,peak_risk=r["max_stop_budget_pct"],
                worst_trade_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
                peak_open=b.peak_open,reduced=sum(bool(b.bits&4) and fraction(meta[t["opened"]])<1
                                                for t in tr),
                refresh_rejects=sum(t["gate"]=="outside_tolerance" for t in b.trace),
                pullbacks=sum(t["kind"]=="pullback" for t in tr)),b
