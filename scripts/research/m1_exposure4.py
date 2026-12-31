"""Independent offline risk-budget tests on unchanged B02 and U04 signals."""
from collections import Counter
from dataclasses import dataclass,replace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import m1_frontier as f
from m1_lab import DAY,ROOT,require,stamp
from m1_limits_rules import EPS,volume
from replay_m1_swing import prices

DOC = ROOT/"docs/research/m1-exposure4-mt5-2026-12-27"
BASE = ("B02","U04")
prepare = f.prepare


@dataclass(frozen=True)
class Profile:
    name: str
    ticket: float
    book: float
    daily: float
    strong_only: bool = False


PROFILES = {p.name:p for p in (
    Profile("P20",2.,3.,3.),Profile("A40",2.,4.,3.),Profile("D40",2.,4.,4.),
    Profile("P25",2.5,4.,4.),Profile("P30",3.,4.,4.),Profile("P35",3.5,4.,4.),
    Profile("P40",4.,4.,4.),Profile("S40",4.,4.,4.,True))}
CODES = tuple(f"{c}-{p}" for c in BASE for p in PROFILES)


def unpack(code):
    require(code in CODES,"Unknown risk profile")
    base,name = code.split("-")
    return base,PROFILES[name]


def save(name,rows):
    f.pace.save(name,rows,DOC)


def read(name):
    return f.pace.read(name,DOC)


def scale(p,raw):
    return 1. if p.strong_only and raw<2 else p.ticket/2


def guard(profile,basis,committed,balance,opening):
    if committed>basis*(profile.book/100)+EPS:
        return "combined"
    if balance-committed<opening*(1-profile.daily/100)-EPS:
        return "day_floor"


class Book(f.FrontierBook):
    parse = staticmethod(unpack)

    def __init__(self,code,info,case,exp,*args,**kw):
        base,self.profile = self.parse(code)
        require(exp.limits and exp.losses and exp.adaptive,"Expected adaptive control")
        # Replace the two fixed 3% checks locally. Keep the inherited signal,
        # size and quote checks. Enforce both profile budgets before submission
        # and independently on the frozen order in annotate().
        super().__init__(base,info,case,replace(exp,limits=False),*args,**kw)
        self.risk_pct = self.profile.ticket

    def budget(self,minute):
        if self.adjusted is not None:
            return self.adjusted
        raw = super().budget(minute)
        return raw*scale(self.profile,raw)

    def sizing(self,minute,*args):
        raw = f.old.RobustBook.budget(self,minute)
        return super().sizing(minute,*args)*scale(self.profile,raw)

    def entry_guard(self,minute,plan,bid,ask):
        reason = super().entry_guard(minute,plan,bid,ask)
        if reason:
            return reason
        bracket = prices(plan,self.signal_close,bid,ask,self.rules.reward)
        if isinstance(bracket,str):
            return bracket
        quote,stop,_ = bracket
        unit = abs(quote+plan.side*self.slip-stop)+self.slip+self.fee
        basis = min(self.balance,self.equity(bid,ask))
        qty = volume(basis*self.risk_pct/100,unit)
        return guard(self.profile,basis,self.reserve(self.active)+qty*unit,self.balance,self.opening)

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        p.original_tier *= scale(self.profile,p.original_tier)
        total = self.reserve(prior)+p.planned
        require(0<p.tier<=self.profile.ticket and
                guard(self.profile,p.basis,total,self.balance,self.opening) is None,
                "Frozen order exceeds planned risk limits")


def run(m,data,code,start,end,*,clock=None,spread=.22,omit=(),book_type=Book,**opts):
    base,profile = book_type.parse(code)
    args,plans,meta = data[base]
    if omit:
        plans = {i:p for i,p in plans.items() if int(m["time"][i])//DAY not in omit}
    b = book_type(code,meta,*args,clock=clock,**opts)
    r = f.pace.s.replay(b,m,plans,start,end,spread=spread,ticks=clock.tape if clock else None)
    tr = b.ledger
    lo,hi = np.searchsorted(m["time"],[start,end])
    curve,high,hit = f.account(tr,np.unique(m["time"][lo:hi]//DAY))
    require(b.initial==1000 and b.leverage==500 and not b.active and b.peak_open<=10 and
            abs(curve[-1]-b.balance)<1e-6 and b.closed_peak+EPS>=high and not b.partials and
            len({t["opened"] for t in tr})==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10,"Account mismatch")
    require(all(t["opened"]//DAY==t["closed"]//DAY and t["closed"]-t["opened"]<=3600 and
                t["context"]!="opposite" and t["portfolio_pct"]<=profile.book+1e-6 and
                t["projected_day_pct"]>=-profile.daily-1e-6 and 0<t["tier"]<=profile.ticket and
                0<t["planned"]<=t["tier"]*t["basis"]/100+EPS and
                abs(t["usd"]-t["lots"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<1e-6
                for t in tr),"Position mismatch")
    if clock:
        filled = {q["minute"]:q for q in b.requests if q["status"]=="filled"}
        require(len(filled)==len(tr) and all(q["status"]!="submitted" for q in b.requests) and
                all((t["lots"],t["entry_ms"],t["entry"])==(filled[stamp(t["opened"])]["lots"],
                    filled[stamp(t["opened"])]["arrival_ms"],filled[stamp(t["opened"])]["fill"])
                    for t in tr),"Frozen orders")
    def peak(key):
        return round(max((t[key] for t in tr),default=0),8)
    return dict(code=code,model=base,profile=profile.name,ticket=profile.ticket,book=profile.book,
                daily=profile.daily,sessions=r["days"],trades=len(tr),buys=r["buy"]["n"],
                sells=r["sell"]["n"],balance=r["balance"],net=r["net_usd"],
                dd_pct=r["equity_drawdown_pct"],peak_closed=round(b.closed_peak,6),
                peak_flat=round(high,6),first_hit_day=hit,peak_risk=r["max_stop_budget_pct"],
                peak_book=peak("portfolio_pct"),peak_gross=peak("gross_at_order"),
                peak_fill=peak("actual_open_pct"),peak_open=b.peak_open,
                worst_trade_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
                median_lot=r["lot_median"],max_lot=r["lot_max"],
                cost_usd=round(sum(t["friction"] for t in tr),6),
                peak_margin_pct=round(b.peak_usage,6),peak_balance_day=r["best_day_usd"],
                worst_day_usd=r["worst_day_usd"],partials=b.partials,
                reduced=sum(t["tier"]<t["original_tier"] for t in tr),
                pullbacks=sum(t["kind"]=="pullback" for t in tr),
                over3=sum(t["planned"]>t["basis"]*.03+EPS for t in tr),
                over35=sum(t["planned"]>t["basis"]*.035+EPS for t in tr),
                combined_skips=b.skips["combined"],day_skips=b.skips["day_floor"]),b
