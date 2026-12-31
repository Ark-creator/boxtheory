"""Offline loss budgets for the existing one-percent exposure experiment."""
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_adds_rules import AddBook
from m1_sizing import STEP, MAX_LOT, MIN_LOT
from m1_lab import require, DAY
from replay_m1_swing import prices

EPS = 1.e-8


@dataclass(frozen=True)
class Policy:
    name: str
    combined: bool = False
    daily: float = 0.
    resize: bool = False


POLICIES = (Policy("Base"),Policy("Combined",True),Policy("Daily",False,2.),
            Policy("Both",True,2.),Policy("Flex",True,2.,True),Policy("Buffer",True,1.8,True))


def volume(budget,unit):
    return min(MAX_LOT,math.floor(max(0.,budget)/unit/STEP+1.e-10)/100)


def decide(policy,basis,balance,opening,reserve,unit):
    """Reject before committing any state. A smaller order is only for daily room."""
    budget = basis*.01
    full = volume(budget,unit)
    if full<MIN_LOT:
        return "volume",1.,False
    if policy.combined and reserve+full*unit>basis*.02+EPS:
        return "combined",1.,False
    if policy.daily:
        remaining = balance-opening*(1-policy.daily/100)-reserve
        if full*unit>remaining+EPS:
            if not policy.resize or volume(remaining,unit)<MIN_LOT:
                return "day_floor",1.,False
            return None,100*remaining/basis,True
    return None,1.,False


class LimitBook(AddBook):
    def __init__(self,case,policy,hot,*,cost=1,clock=None,pre=0,wire=0):
        super().__init__(case,cost,hot=hot,clock=clock,pre=pre,transport=wire)
        require(policy in POLICIES and self.leverage==500 and self.initial==1000 and
                self.daily_limit==self.slots==10 and not self.trail and not self.partial,
                "Account or policy mismatch")
        self.policy = policy
        self.risk_pct = 1.
        self.opening = self.balance
        self.worst_mark = 0.
        self.resized = False

    def step(self,minute,*args,**kwargs):
        if minute//DAY!=self.day:
            require(not self.active,"Overnight risk")
            self.opening = self.balance
        return super().step(minute,*args,**kwargs)

    def mark(self,values):
        super().mark(values)
        self.worst_mark = min(self.worst_mark,100*(float(np.min(values))/self.opening-1))

    def reserve(self,positions):
        # Preserve the original commitment if a fill improved. Reserve extra
        # for any worse actual entry that moved further away from its stop.
        return sum(max(p.planned,(p.risk+self.slip+self.fee)*p.lots) for p in positions)

    def entry_guard(self,minute,plan,bid,ask):
        self.risk_pct,self.resized = 1.,False
        reason = super().entry_guard(minute,plan,bid,ask)
        if reason:
            return reason
        bracket = prices(plan,self.signal_close,bid,ask,self.rules.reward)
        if isinstance(bracket,str):
            return bracket
        quote,stop,_ = bracket
        unit = abs(quote+plan.side*self.slip-stop)+self.slip+self.fee
        basis = min(self.balance,self.equity(bid,ask))
        if basis<=0:
            return "volume"
        reason,self.risk_pct,self.resized = decide(self.policy,basis,self.balance,self.opening,
                                                 self.reserve(self.active),unit)
        return reason

    def verify(self,p,previous):
        committed = self.reserve(previous)+p.planned
        p.request_open = 100*committed/p.basis
        p.projected = 100*((self.balance-committed)/self.opening-1)
        p.session_open = self.opening
        require(p.planned<=p.basis*.01+EPS,"Ticket budget exceeded")
        if self.policy.combined:
            require(committed<=.02*p.basis+EPS,"Combined order budget exceeded")
        if self.policy.daily:
            require(self.balance-committed+EPS>=self.opening*(1-self.policy.daily/100),
                    "Daily budget exceeded")

    def select(self,minute,plan,close,bid,ask,times,first):
        # AddBook invokes entry_guard on a private snapshot at the first quote.
        # Save the reservation before any other fills in transit.
        before = len(self.requests)
        idx,status = super().select(minute,plan,close,bid,ask,times,first)
        if len(self.requests)>before:
            p = self.pending
            self.verify(p,self.active)
            full = volume(p.basis*.01,p.risk+self.slip+self.fee)
            p.reduced = p.lots+EPS<full
            self.requests[-1].update(open_pct=p.request_open,day_after_stops_pct=p.projected,
                                     reduced=p.reduced)
        return idx,status

    def enter(self,minute,plan,close,bid,ask):
        try:
            reason = super().enter(minute,plan,close,bid,ask)
            if not reason:
                p = self.active[-1]
                if not self.clock:
                    self.verify(p,self.active[:-1])
                    p.reduced = self.resized
                # Record actual exposure without cancelling an adverse fill.
                actual = sum((x.risk+self.slip+self.fee)*x.lots for x in self.active)
                p.filled_open = 100*actual/p.basis
                p.filled_day = 100*((self.balance-actual)/self.opening-1)
            return reason
        finally:
            self.risk_pct = 1.

    def finish(self,minute,event):
        p = event[-1]
        super().finish(minute,event)
        self.ledger[-1].update(opening=p.session_open,request_open_pct=p.request_open,
                               projected_day_pct=p.projected,reduced=p.reduced,
                               fill_open_pct=p.filled_open,fill_day_pct=p.filled_day)
