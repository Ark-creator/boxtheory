"""Filter existing G15D4 and GJ4 proposals using completed gold candles only."""
from dataclasses import dataclass
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_g15exit as control
from m1_g15exit import j,stamp,DAY,EPS,ROOT,require

DOC = ROOT/"docs/research/m1-entryguard-mt5-2026-12-28"
BENCH = ("G15D4","GJ4")
NEW = ("E01","E02","E03","E04","E05")
PROTECTED = (*BENCH,*NEW)
SELECTIVE = ("GJ4","E05")
LIMITS = dict.fromkeys(PROTECTED,4.)
REASONS = ("trend_veto","range_veto","turn_veto")
RULES = {**dict.fromkeys(BENCH,()),**{name:(k,)for name,k in zip(NEW,REASONS)},
         "E04":REASONS,"E05":REASONS}


def panel():
    return tuple(name+"-P35" for name in PROTECTED)


def read(name):
    return j.f.pace.read(name,DOC)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def parent(name):
    require(name in PROTECTED,"Unknown model")
    return "GJ4" if name in SELECTIVE else "G15D4"


@dataclass(frozen=True)
class Context(j.Context):
    hour:float
    floor30:float
    roof30:float
    last_close:float
    body:float
    prior_high:float
    prior_low:float


def features(m,i,ctx):
    require(i>=61 and int(m["time"][i])-int(m["time"][i-61])==3660,"Incomplete M1 history")
    delta = np.diff(m["close"][i-61:i])
    length = float(np.abs(delta).sum())
    last = float(m["close"][i-1])
    return Context(**vars(ctx),hour=float(delta.sum())/length if length>EPS else 0.,
        floor30=float(m["low"][i-31:i-1].min()),roof30=float(m["high"][i-31:i-1].max()),
        last_close=last,body=last-float(m["open"][i-1]),
        prior_high=float(m["high"][i-2]),prior_low=float(m["low"][i-2]))


def prepare(study):
    m,data = control.prepare(study)
    _,plans,info = data["U04"]
    for i in plans:
        t = int(m["time"][i])
        info[t] = features(m,i,info[t])
    return m,data


def tags(ctx,side):
    require(side in (1,-1),"Invalid direction")
    reasons = []
    if side*ctx.hour<=-.20+EPS and ctx.m15==ctx.m30==-side:
        reasons.append("trend_veto")
    if abs(ctx.efficiency)<=.20+EPS and ctx.turns>=10:
        mid = round((ctx.floor30+ctx.roof30)*.5,6)
        if (mid<ctx.last_close<=ctx.roof30 if side==1 else ctx.floor30<=ctx.last_close<mid):
            reasons.append("range_veto")
    if min(abs(ctx.fast),abs(ctx.earlier))+EPS>=.20 and ctx.fast*ctx.earlier<0:
        beyond = ctx.last_close>ctx.prior_high if side==1 else ctx.last_close<ctx.prior_low
        if not (side*ctx.fast>0 and side*ctx.body>0 and beyond):
            reasons.append("turn_veto")
    return tuple(reasons)


def veto(name,ctx,side):
    return next((k for k in tags(ctx,side) if k in RULES[name]),None)


class Book(control.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unknown entry test or profile")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        require(code in panel(),"Unknown entry test or profile")
        name = code.split("-")[0]
        super().__init__(parent(name)+"-P35",*args,**opts)
        self.variant = name
        self.rejected = {}

    def entry_guard(self,minute,plan,bid,ask):
        ctx = self.info[minute]
        first = j.prior.gate(self.protection,ctx,plan.side,ask-bid+2*self.slip+self.fee)
        if first:
            return first
        why = veto(self.variant,ctx,plan.side)
        if why:
            self.rejected[minute] = why
            return why
        return j.base.Book.entry_guard(self,minute,plan,bid,ask)

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        require(not veto(self.variant,self.info[minute],p.side),"Rejected order filled")

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        ctx = self.info[t["opened"]]
        t.update(hour=ctx.hour,floor30=ctx.floor30,roof30=ctx.roof30,last_close=ctx.last_close,
                 body=ctx.body,prior_high=ctx.prior_high,prior_low=ctx.prior_low,
                 flags=" ".join(tags(ctx,t["side"])))


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = control.run(m,data,code,a,z,book_type=book_type,**opts)
    require(b.name==parent(b.variant) and b.variant==r["model"] and b.limit==4.,"Wrong entry model")
    r.update({k:sum(v==k for v in b.rejected.values()) for k in REASONS})
    return r,b
