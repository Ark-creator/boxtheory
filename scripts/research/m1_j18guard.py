"""A closed-candle cost and conflict filter over frozen J18. Offline study."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend as j
from m1_u04blend import ROOT, EPS, require, stamp, DAY, prepare

DOC = ROOT/"docs/research/m1-j18guard-mt5-2026-12-27"
BENCH = ("J12D1","G15D4","J18")


@dataclass(frozen=True)
class Rule:
    minimum: float
    conflict: str
    brake: bool


RULES = {f"K{i:02d}":Rule(*v) for i,v in enumerate(product(
    (2.,3.,4.),("half","skip"),(False,True)),1)}


def read(name):
    return j.f.pace.read(name,DOC)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def chosen():
    pick, = [x for x in read("selection") if x["selected"]=="True"]
    name = pick["model"]
    require(name in RULES and all(str(v)==pick[k] for k,v in vars(RULES[name]).items()),
            "Selected rule does not match source")
    return name


def panel():
    return tuple(s+"-P35" for s in (*BENCH,chosen()))


def opposition(ctx,side):
    return sum((side*ctx.fast<=-.2+EPS,side*ctx.earlier<=-.2+EPS,ctx.m5==-side))


def gate(rule,ctx,side,cost):
    if ctx.atr+EPS<1.5*cost:
        return "atr_cost"
    if rule.conflict=="skip" and opposition(ctx,side)>=2:
        return "confirmation"


def weight(rule,ctx,side,cost,basis,peak):
    low = ctx.atr+EPS<rule.minimum*cost
    conflict = rule.conflict=="half" and opposition(ctx,side)>=2
    loss = rule.brake and basis<=.96*peak+EPS
    return .5**(int(low)+int(conflict)+int(loss))


def resolve(code):
    name,profile = code.split("-")
    require(profile=="P35" and (name in RULES or name in BENCH),"Invalid strategy")
    return ("J18-P35",RULES[name]) if name in RULES else (code,None)


class Book(j.Book):
    @staticmethod
    def parse(code):
        # The parent re-parses its U04 base during construction.
        if code=="U04-P35":
            return j.Book.parse(code)
        return j.Book.parse(resolve(code)[0])

    def __init__(self,code,*args,**kwargs):
        parent,self.guard = resolve(code)
        super().__init__(parent,*args,**kwargs)

    def entry_guard(self,minute,plan,bid,ask):
        if self.guard is not None:
            why = gate(self.guard,self.info[minute],plan.side,ask-bid+2*self.slip+self.fee)
            if why:
                return why
        return super().entry_guard(minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if self.guard is None or basis<=0:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        ctx = self.info[minute]
        factor = weight(self.guard,ctx,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        raw = j.f.old.RobustBook.budget(self,minute)
        tier = raw*j.base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS<8*spread:
            tier *= .5
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        free = max(0.,factor*self.limit*basis/ask-sum(x.lots for x in positions))
        return min(tier*factor,100*free*unit/basis)

    def annotate(self,minute,p,positions):
        super().annotate(minute,p,positions)
        if self.guard is not None:
            cost = p.entry_spread+2*self.slip+self.fee
            ctx = self.info[minute]
            require(not gate(self.guard,ctx,p.side,cost),"Forbidden trade")
            p.factor = weight(self.guard,ctx,p.side,cost,p.basis,p.order_peak)
            p.ceiling = self.limit*p.factor
            require(p.gross<=p.ceiling+EPS and p.tier<=p.original_tier*p.factor+EPS,"Order exceeds limits")


def run(m,data,code,a,z,*,book_type=Book,**opts):
    return j.run(m,data,code,a,z,book_type=book_type,**opts)
