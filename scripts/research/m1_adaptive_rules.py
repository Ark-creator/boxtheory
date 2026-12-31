"""Risk and execution policies for offline M1 gold research."""
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_adds_rules import AddBook
from m1_limits_rules import volume, EPS
from m1_lab import DAY, require
from replay_m1_swing import prices


@dataclass(frozen=True)
class Experiment:
    code: str
    description: str
    signal: str = "original"
    adaptive: bool = False
    losses: bool = False
    limits: bool = False
    refresh: bool = False
    trail: bool = False


COMBINED = dict(adaptive=True,losses=True,limits=True,refresh=True,trail=True)
EXPERIMENTS = [
    Experiment("Base","Original 2% risk"),
    Experiment("R01","M30 confirms breakout buys",signal="confirmed"),
    Experiment("R02","Retest before breakout buys",signal="retest"),
    Experiment("R03","Size by confirmation",adaptive=True),
    Experiment("R04","Reduce size after losses",adaptive=True,losses=True),
    Experiment("R05","Add two 3% limits",adaptive=True,losses=True,limits=True),
    Experiment("R06","Bounded quote refresh",refresh=True),
    Experiment("R07","Volatility trailing stop",trail=True),
    Experiment("R08","All controls, original entries",**COMBINED),
    Experiment("R09","All controls plus M30",signal="confirmed",**COMBINED),
    Experiment("R10","All controls plus retest",signal="retest",**COMBINED)
]


def tier(e,strong,streak):
    if e.losses and streak:
        return .75 if streak==1 else .50
    return 2. if not e.adaptive or strong else 1.


class ClosedATR:
    """ATR14 at the open of minute i includes true ranges i-14 through i-1."""
    def __init__(self,m):
        self.t = np.ascontiguousarray(m["time"])
        prev = m["close"][:-1]
        ranges = np.maximum(m["high"][1:],prev)-np.minimum(m["low"][1:],prev)
        self.atr = np.round(np.lib.stride_tricks.sliding_window_view(ranges,14).mean(axis=1),8)

    def __call__(self,minute):
        i = int(self.t.searchsorted(minute))
        require(15<=i<len(self.t) and self.t[i]==minute and minute-self.t[i-15]==900,
                "Incomplete trailing range")
        return float(self.atr[i-15])


class AdaptiveBook(AddBook):
    def __init__(self,case,e,hot, strong, atr, *,cost=1,clock=None,pre=0,wire=0,extra=0):
        super().__init__(case,cost,hot=hot,clock=clock,pre=pre,transport=wire)
        require(self.initial==1000 and self.leverage==500 and self.daily_limit==self.slots==10,
                "Unexpected account")
        self.exp,self.strong,self.atr = e,strong,atr
        self.trail = e.trail
        require(isinstance(extra,int) and extra>=0,"Invalid extra check delay")
        self.extra = extra
        self.streak = 0
        self.risk_pct = 2.
        self.opening = self.balance
        self.managed_at = None

    def step(self,minute,*args,**kwargs):
        if minute//DAY!=self.day:
            require(not self.active,"Overnight risk")
            self.opening = self.balance
        return super().step(minute,*args,**kwargs)

    def manage(self,minute,bid,ask):
        # On the tape AddBook settles gaps before preparing a request. Its
        # second pass at the same timestamp must not move the stop twice.
        if not self.trail or self.managed_at==minute:
            return
        self.managed_at = minute
        for p in self.active:
            side = p.side
            mark = bid if side==1 else ask
            if p.opened>=minute or side*(mark-p.entry)+EPS<1.5*p.risk:
                continue
            gap = 2*self.atr(minute)
            candidate = side*math.floor((side*mark-gap)*100+1e-9)/100
            if (side*(candidate-p.stop)>EPS and side*(candidate-p.entry)+EPS>=self.slip+self.fee
                    and min(side*(mark-candidate),side*(p.target-mark))+EPS>=.20):
                p.stop = candidate
                self.trail_updates += 1

    def budget(self,minute):
        return tier(self.exp,minute in self.strong,self.streak)

    def reserve(self,positions):
        # Ticket.risk is measured from the original stop, even after a trail.
        return sum(max(p.planned,(p.risk+self.slip+self.fee)*p.lots) for p in positions)

    def entry_guard(self,minute,plan,bid,ask):
        reason = super().entry_guard(minute,plan,bid,ask)
        if reason:
            return reason
        self.risk_pct = self.budget(minute)
        if not self.exp.limits:
            return
        bracket = prices(plan,self.signal_close,bid,ask,self.rules.reward)
        if isinstance(bracket,str):
            return bracket
        quote,stop,_ = bracket
        unit = abs(quote+plan.side*self.slip-stop)+self.slip+self.fee
        basis = min(self.balance,self.equity(bid,ask))
        lots = volume(basis*self.risk_pct/100,unit)
        total = self.reserve(self.active)+lots*unit
        if total>basis*.03+EPS:
            return "combined"
        if self.balance-total<self.opening*.97-EPS:
            return "day_floor"

    def annotate(self,minute,p,prior):
        p.tier,p.streak,p.strong = self.budget(minute),self.streak,minute in self.strong
        p.day_start = self.opening
        committed = self.reserve(prior)+p.planned
        p.book_pct = 100*committed/p.basis
        p.projected = 100*((self.balance-committed)/self.opening-1)
        require(p.planned<=p.basis*p.tier/100+EPS,"Sizing mismatch")
        if self.exp.limits:
            require(committed<=.03*p.basis+EPS and self.balance-committed>=.97*self.opening-EPS,
                    "Portfolio limits exceeded")
        if self.clock:
            self.requests[-1].update(tier=p.tier,streak=p.streak,strong=p.strong,book_pct=p.book_pct,
                                      projected=p.projected)

    def prepare(self,minute,plan,close,bid,ask,times,first,refresh):
        count = len(self.requests)
        q,status = super().select(minute,plan,close,bid,ask,times,first)
        if len(self.requests)>count:
            self.annotate(minute,self.pending,self.active)
            self.requests[-1].update(refresh=refresh)
        return q,status


    def select(self,minute,plan,close,bid,ask,times,first):
        q,status = self.prepare(minute,plan,close,bid,ask,times,first,False)
        if not self.exp.refresh or status!="quote_changed" or self.active:
            return q,status
        # Price changes are observed only at the scheduled dispatch check.
        # Never reprice once an order has been submitted.
        check = int(times[0])+self.pre
        j = int(times.searchsorted(check,side="right"))-1
        require(j>=0 and int(times[j])<=check,"Missing check quote")
        delta = max(abs(bid[j]-bid[0]),abs(ask[j]-ask[0]))
        if delta>min(.10,.05*plan.atr)+EPS:
            return None,"outside_tolerance"
        observed = times[j:].copy()
        observed[0] = check
        old_pre,self.pre = self.pre,self.extra
        try:
            offset,reason = self.prepare(minute,plan,close,bid[j:],ask[j:],observed,0,True)
        finally:
            self.pre = old_pre
        return (None if offset is None else offset+j),reason

    def enter(self,minute,plan,close,bid,ask):
        try:
            reason = super().enter(minute,plan,close,bid,ask)
            if not reason:
                p = self.active[-1]
                if not self.clock:
                    self.annotate(minute,p,self.active[:-1])
                p.refreshed = bool(self.clock and self.requests[-1]["refresh"])
                p.actual_pct = 100*sum((x.risk+self.slip+self.fee)*x.lots for x in self.active)/p.basis
            return reason
        finally:
            self.risk_pct = 2.

    def finish(self,minute,event):
        p = event[-1]
        super().finish(minute,event)
        trade = self.ledger[-1]
        trade.update(tier=p.tier,streak=p.streak,strong=p.strong,day_open=p.day_start,
                     portfolio_pct=p.book_pct,projected_day_pct=p.projected,
                     actual_open_pct=p.actual_pct,refreshed=p.refreshed)
        if trade["usd"]<0:
            self.streak += 1
        elif trade["usd"]>0:
            self.streak = 0
