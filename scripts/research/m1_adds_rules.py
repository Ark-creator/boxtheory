"""Offline additions and order timing for the fixed E06/L21 signal stream."""
import sys
from copy import copy
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_lab_rules import LabBook, Model, EPS
from m1_execution_study import require, stamp


@dataclass(frozen=True)
class AddPolicy(Model):
    momentum: int = 3
    add_r: float = .25
    adaptive: bool = True
    capacity: int = 10
    interval: int = 1
    source: str = "both"


POLICIES = [
    AddPolicy("L21",description="0.25R additions"),
    AddPolicy("E06",description="0.50R additions",add_r=.5),
    AddPolicy("L19",description="Single position",capacity=1),
    AddPolicy("L20",description="1R additions",add_r=1.),
    AddPolicy("A01",description="Two positions",capacity=2),
    AddPolicy("A02",description="Three positions",capacity=3),
    AddPolicy("A03",description="Four positions",capacity=4),
    AddPolicy("A04",description="Three-minute spacing",interval=3),
    AddPolicy("A05",description="Five-minute spacing",interval=5),
    AddPolicy("A06",description="Graduated add threshold"),
    AddPolicy("A07",description="1R from third ticket"),
    AddPolicy("A08",description="Regular adds only",source="regular"),
    AddPolicy("A09",description="Breakout adds only",source="breakout"),
    AddPolicy("A10",description="Two positions, five minutes",capacity=2,interval=5)
]


class AddBook(LabBook):
    def __init__(self,case,cost=1,proxy=None,*,hot=(),clock=None,pre=0,transport=0):
        super().__init__(case,cost,proxy,hot=hot,clock=clock)
        require(pre>=0 and transport>=0 and not self.trail, "Unsupported timing policy")
        require(clock is not None or (pre==0 and transport==0),
                "Execution delays need recorded quotes")
        self.pre,self.transport = pre,transport
        self.requests = []

    def entry_guard(self,minute,plan,bid,ask):
        reason = super().entry_guard(minute,plan,bid,ask)
        if reason or not self.active:
            return reason
        c,count = self.case,len(self.active)
        if count>=c.capacity:
            return "ticket_cap"
        if minute-self.last_entry < c.interval*60:
            return "spacing_add"
        if c.source!="both" and (plan.period==1)!=(c.source=="breakout"):
            return "source"
        if c.name in ("A06","A07") and count>1:
            required = min(1.,count*.25) if c.name=="A06" else 1.
            for p in self.active:
                mark = bid if p.side==1 else ask
                gain = (mark-p.entry)*p.side - self.slip - self.fee
                if gain+EPS < required*(p.risk+self.slip+self.fee):
                    return "deeper_threshold"

    def step(self,minute,bid,ask,plan,close,*,low=None,high=None,attempt=0):
        if self.clock and plan is not None:
            require(attempt in (0,None) and len(bid)>0,"First-quote tests only")
            # Settle price gaps and expiries BEFORE freezing a new request.
            # Calling again at the first quote cannot double an exit. No
            # trailing/partial decisions are enabled for these policies.
            super().step(minute,bid[:1],ask[:1],None,close,attempt=0)
        super().step(minute,bid,ask,plan,close,low=low,high=high,attempt=attempt)

    def select(self,minute,plan,close,bid,ask,times,first):
        if first is None:
            return None,"expired"
        require(first==0,"Orders must originate at first quote")
        # A shadow book sizes the request using only the submission quote.
        # Existing tickets are read-only during enter. No balances, position
        # lists, margins, trade counts or equity peaks leak into the real book.
        preview = copy(self)
        preview.clock = None
        preview.active = list(self.active)
        preview.audit,preview.trace = [],[]
        preview.attempt = 0
        preview.bid,preview.ask = bid[:1],ask[:1]
        preview.cursor = 1
        reason = LabBook.enter(preview,minute,plan,close,float(bid[0]),float(ask[0]))
        if reason:
            return None,reason
        p = preview.active[-1]
        self.pending = p
        send = int(times[0])+self.pre
        arrival = send+self.transport
        request = dict(minute=stamp(minute),side=p.side,added=p.added,period=p.period,
                       decision_ms=int(times[0])-minute*1000,send_ms=send-minute*1000,
                       arrival_ms=arrival-minute*1000,
                       quote=float(ask[0] if p.side==1 else bid[0]),lots=p.lots,
                       stop=p.stop,target=p.target,basis=p.basis,
                       planned_pct=100*p.planned/p.basis,
                       fill_quote=None,fill=None,fill_stop_pct=None,transit_move=None,
                       status="preflight")
        self.requests.append(request)
        if send//1000-minute>=10 or send//1000-int(times[0])//1000>5:
            request["status"]="late"
            return None,"late"
        at_send = int(times.searchsorted(send,side="right"))-1
        if bid[at_send]!=bid[0] or ask[at_send]!=ask[0]:
            request["status"]="quote_changed"
            return None,"quote_changed"
        require(arrival<(minute+60)*1000, "Cross-minute latency needs another event queue")
        q = int(times.searchsorted(arrival,side="right"))-1
        require(q>=at_send and int(times[q])<=arrival,"Future fill quote")
        request["status"]="submitted"
        return q,"frozen"

    def enter(self,minute,plan,close,bid,ask):
        if not self.clock:
            return super().enter(minute,plan,close,bid,ask)
        self.through(self.attempt)
        p = self.pending
        order = self.requests[-1]
        require(order["status"]=="submitted" and p.opened==minute,"No matching request")
        quote = ask if p.side==1 else bid
        trigger = bid if p.side==1 else ask
        price = quote+p.side*self.slip
        order.update(fill_quote=quote,transit_move=round(p.side*(quote-order["quote"]),8))
        reason = None
        if (min(p.side*(trigger-p.stop),p.side*(p.target-trigger))+EPS < .20
                or min(p.side*(price-p.stop),p.side*(p.target-price))<=0):
            reason = "arrival_bracket"
        elif (quote/self.leverage+ask-bid+2*self.slip+self.fee)*p.lots > self.equity(bid,ask)-self.margin()+EPS:
            reason = "arrival_margin"
        self.audit.append(dict(time=stamp(minute),decision=reason or "opened"))
        order["status"] = reason or "filled"
        if reason:
            return reason
        # Bracket and quantity are locked. Never use movement in transit to
        # recalculate lots or to avoid an unfavorable, still executable order.
        p.entry,p.entry_spread,p.margin_per_lot = price,ask-bid,quote/self.leverage
        p.entry_ms = order["arrival_ms"]
        p.combined = 100*(p.planned+sum(x.planned for x in self.active))/p.basis
        p.stop_pct_at_fill = (p.risk+self.slip+self.fee)*p.lots*100/p.basis
        order.update(fill=price,fill_stop_pct=p.stop_pct_at_fill)
        self.active.append(p)
        self.entries += 1
        self.last_entry = minute
        self.max_stop_budget_pct = max(self.max_stop_budget_pct,order["planned_pct"])
        self.peak_open = max(self.peak_open,len(self.active))
        self.mark(self.equity(bid,ask))
