"""Archived MT5 simulations only. Adaptive order size and gap limits for U04."""
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_hybrid as prior
import m1_u04adaptive as adaptive
from m1_hybrid import ROOT,base,EPS,require,stamp,DAY,TIERS,f,prepare

DOC = ROOT/"docs/research/m1-u04shield-mt5-2026-12-27"
BENCH = ("U04","V04")


@dataclass(frozen=True)
class Policy:
    mode: str
    minimum: float
    trigger: float | None
    distance: float | None
    omit: int = 0


RULES = dict.fromkeys(BENCH)
for i,(mode,m,(trigger,distance)) in enumerate(product(
        ("size","one","two","mixed"),(2.,3.),((None,None),(1.25,1.5),(1.75,2.))),1):
    RULES[f"G{i:02d}"] = Policy(mode,m,trigger,distance)


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def chosen():
    pick, = [r["model"] for r in read("selection") if r["selected"]=="True"]
    require(pick in RULES and pick.startswith("G"),"Frozen model")
    return pick


def panel():
    return tuple(m+"-"+p for m in (*BENCH,chosen()) for p in TIERS)


def unpack(code):
    name,p = code.split("-")
    require(p in TIERS and name[:3] in RULES,"Unknown profile or model")
    r = RULES[name[:3]]
    if len(name)>3:
        require(r and name[3:] in ("D1","D2","D3","D4"),"Unknown removal")
        r = replace(r,omit=int(name[-1]))
    return r,base.PROFILES[p]


def confirmations(ctx,side):
    return (ctx.m5,ctx.m15 if side==1 else ctx.m30).count(side)


def gate(r,ctx,side,cost):
    if r.omit==1:
        return
    if ctx.atr+EPS<r.minimum*cost:
        return "atr_cost"
    if ctx.ratio+EPS>=2.:
        return "condition"
    if r.mode=="size" or r.omit==4:
        return
    n = confirmations(ctx,side)
    if n==2 or n==1 and (r.mode=="one" or (r.mode=="mixed" and ctx.turns>=10
           and abs(ctx.efficiency)<=.25+EPS and ctx.atr+EPS>=3.5*cost)):
        return
    return "confirmation"


def weight(r,ctx,side,cost,basis,peak):
    if r.omit in (1,2):
        return 1.
    weak = confirmations(ctx,side)<2
    noisy = ctx.ratio>1.5+EPS or ctx.atr+EPS<1.5*r.minimum*cost
    loss = basis<=.96*peak+EPS
    return .5**(int(weak)+int(noisy)+int(loss))


class Book(adaptive.Book):
    @staticmethod
    def parse(code):
        return "U04",unpack(code)[1]

    def __init__(self,code,*args,**opts):
        self.protection,p = unpack(code)
        super().__init__("U04-"+p.name if self.protection else code,*args,**opts)
        if self.protection:
            self.limit = 4.
            self.policy_rule = self.protection
            self.trail = self.protection.trigger is not None and self.protection.omit not in (1,3)

    def entry_guard(self,minute,plan,bid,ask):
        if not self.protection:
            return super().entry_guard(minute,plan,bid,ask)
        why = gate(self.protection,self.info[minute],plan.side,ask-bid+2*self.slip+self.fee)
        return why or base.Book.entry_guard(self,minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if not self.protection:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis<=0:
            return 0.
        ctx = self.info[minute]
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        factor = weight(self.protection,ctx,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        free = max(0.,factor*self.limit*basis/ask-sum(x.lots for x in positions))
        return min(tier*factor,100*free*unit/basis)

    def annotate(self,minute,p,positions):
        super().annotate(minute,p,positions)
        p.factor,p.ceiling,p.order_peak = 1.,self.limit,self.closed_peak
        if self.protection:
            cost = p.entry_spread+2*self.slip+self.fee
            ctx = self.info[minute]
            require(not gate(self.protection,ctx,p.side,cost),"Rejected order")
            p.factor = weight(self.protection,ctx,p.side,cost,p.basis,self.closed_peak)
            p.ceiling = p.factor*self.limit
            require(p.gross<=p.ceiling+EPS and p.tier<=p.original_tier*p.factor+EPS,
                    "Adaptive position limit")

    def finish(self,minute,event):
        super().finish(minute,event)
        p = event[-1]
        ctx = self.info[p.opened]
        self.ledger[-1].update(ceiling=p.ceiling,factor=p.factor,order_peak=p.order_peak,
               entry_atr=ctx.atr,m5=ctx.m5,m15=ctx.m15,turns=ctx.turns,efficiency=ctx.efficiency)


def run(m,data,code,a,z,*,book_type=Book,**opts):
    row,b = adaptive.run(m,data,code,a,z,book_type=book_type,**opts)
    require(not b.limit or row["peak_gross"]<=b.limit+EPS,"Order cap")
    require(b.trail or (not b.moves and all(t["sl"]==t["original_sl"]for t in b.ledger)),"Fixed stops")
    row.update(discounted=sum(t["factor"]<1 for t in b.ledger),
               active_sessions=len({t["opened"]//DAY for t in b.ledger}))
    return row,b
