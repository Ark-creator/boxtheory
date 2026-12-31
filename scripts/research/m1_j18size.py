"""Offline J18 sizing study. The gross limit applies to the proposed order and open lots."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend as j
from m1_u04blend import ROOT,EPS,DAY,require,stamp,prepare

DOC = ROOT/"docs/research/m1-j18size-mt5-2026-12-27"
LIMITS = {"48":4.8,"80":8.,"120":12.}
BENCH = ("U04","J18","JU")
FIXED = tuple("F"+s for s in LIMITS)
ADAPT = tuple("A"+s for s in LIMITS)


@dataclass(frozen=True)
class Rule:
    votes: int
    minimum: float
    brake: int


RULES = {f"R{k:02d}":Rule(*args)for k,args in enumerate(product((2,3),(2.,3.,4.),(4,6)),1)}


def panel():
    return tuple(m+"-P35" for m in (*BENCH,*FIXED,*ADAPT))


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def chosen():
    t, = [r for r in read("selection") if r["selected"]=="True"]
    rule = RULES[t["model"]]
    require(all(str(v)==t[k]for k,v in vars(rule).items()),"Selection mismatch")
    return rule


def votes(ctx,side):
    return sum((ctx.m5==side,(ctx.m15 if side==1 else ctx.m30)==side,
                side*ctx.efficiency+EPS>=.2,side*ctx.fast+EPS>=.2))


def ceiling(rule,limit,ctx,side,cost,basis,peak):
    if rule is None:
        return limit
    n = votes(ctx,side)
    if (basis<=(1-rule.brake/100)*peak+EPS or ctx.atr+EPS<1.5*cost
            or ctx.ratio+EPS>=2 or n==0):
        return 2.
    if (n>=rule.votes and ctx.atr+EPS>=rule.minimum*cost and ctx.ratio<=1.5+EPS
            and ctx.last_tr+EPS<2.4*ctx.atr):
        return limit
    return 4.


class Book(j.Book):
    @staticmethod
    def parse(code):
        require(code in panel(),"Unknown profile")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,trial=None,**opts):
        self.parse(code)
        name = code.split("-")[0]
        self.rule = None
        super().__init__("U04-P35" if name=="U04" else "J18-P35",*args,**opts)
        if name=="JU":
            self.limit = float("inf")
        if name in (*FIXED,*ADAPT):
            self.limit = LIMITS[name[1:]]
        if name in ADAPT:
            self.rule = chosen() if trial is None else RULES[trial]
        else:
            require(trial is None,"Reference cannot be trained")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        nominal = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if self.rule is None or basis<=0:
            return nominal
        cap = ceiling(self.rule,self.limit,self.info[minute],side,
                      spread+2*self.slip+self.fee,basis,self.closed_peak)
        free = max(0.,cap*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(nominal,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        if self.rule:
            p.ceiling = ceiling(self.rule,self.limit,self.info[minute],p.side,
                                p.entry_spread+2*self.slip+self.fee,p.basis,p.order_peak)
            require(p.gross<=p.ceiling+EPS and p.factor==1.,"Adaptive gross capacity")


def run(m,data,code,a,z,*,book_type=Book,**opts):
    # The original blend wrapper asserts a four-times limit, so use the same underlying
    # replay with each account's actual ceiling checked separately at every decision.
    r,b = j.base.run(m,data,code,a,z,book_type=book_type,**opts)
    tr = b.ledger
    require(all((not t["ceiling"] or t["gross_at_order"]<=t["ceiling"]+EPS) and
                t["side"]*(t["sl"]-t["original_sl"])>=-EPS and
                (t["trail_eligible"] or t["sl"]==t["original_sl"]) for t in tr),"Cap or stop")
    r.update(model=code.split("-")[0],trail_updates=b.trail_updates,trail_exits=b.trailing_exits,
             active_sessions=len({t["opened"]//DAY for t in tr}),
             median_gross=round(median(t["gross_at_order"] for t in tr),6) if tr else 0.,
             low=sum(t["ceiling"]==2 for t in tr),ordinary=sum(t["ceiling"]==4 for t in tr),
             boosted=sum(t["ceiling"]==b.limit for t in tr) if b.rule else 0,
             above_four=sum(t["gross_at_order"]>4+EPS for t in tr))
    return r,b
