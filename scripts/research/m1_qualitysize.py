"""Adaptive size for three fixed gold entry rules. Offline use only."""
from pathlib import Path
from typing import NamedTuple
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_entryguard as control
from m1_entryguard import j,prepare,veto,REASONS,DAY,EPS,stamp,ROOT,require

DOC = ROOT/"docs/research/m1-qualitysize-mt5-2026-12-28"
BENCH = ("G15D4","E02","E03")
FAMILIES = {p+s:p for p in BENCH for s in ("","U","Q","R")}
NEW = tuple(k for k,p in FAMILIES.items() if k!=p)
PROTECTED = tuple(FAMILIES)
LIMITS = dict.fromkeys(PROTECTED,4.)
RULES = {k:control.RULES[p] for k,p in FAMILIES.items()}
BASE_RULE = j.prior.unpack("G15D4-P35")[0]


def parent(name):
    require(name in FAMILIES,"Unknown order sizing model")
    return FAMILIES[name]


def mode(name):
    return name[len(parent(name)):] or "original"


def panel():
    return tuple(name+"-P35"for name in FAMILIES)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


class Size(NamedTuple):
    quality:int
    adverse:bool
    original_factor:float
    factor:float
    restored:bool


def size(name,ctx,side,cost,basis,peak):
    require(side in (-1,1) and basis>0 and peak>0 and cost>0,"Invalid size inputs")
    setting = mode(name)
    quality = sum((side*ctx.body>0,side*ctx.fast+EPS>=.20,ctx.m15==side,ctx.m30==side))
    adverse = (side*ctx.hour<=-.20+EPS or ctx.last_tr+EPS>=2.4*ctx.atr or
               (ctx.turns>=10 and abs(ctx.efficiency)<=.20+EPS) or
               ctx.ratio>1.5+EPS or ctx.atr+EPS<3*cost)
    base = j.prior.weight(BASE_RULE,ctx,side,cost,basis,peak)
    restore = (setting=="R" and not adverse and quality>=3 and base==.5 and
               j.confirmations(ctx,side)<2 and basis>.96*peak+EPS)
    if setting=="original":
        factor = base
    elif setting=="U":
        factor = base*.75
    elif restore:
        factor = .75
    else:
        factor = base*(.5 if adverse or quality<=1 else .75 if quality==2 else 1.)
    return Size(int(quality),bool(adverse),base,factor,bool(restore))


class Book(control.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unknown model or risk budget")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        require(code in panel(),"Unknown model or risk budget")
        model = code.split("-")[0]
        super().__init__(parent(model)+"-P35",*args,**opts)
        self.model = model
        require(self.protection==BASE_RULE and self.limit==4. and self.trail,"Changed protection")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if basis<=0:
            return 0.
        ctx = self.info[minute]
        raw = j.f.old.RobustBook.budget(self,minute)
        tier = raw*j.base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS<8*spread:
            tier *= .5
        factor = size(self.model,ctx,side,spread+2*self.slip+self.fee,basis,self.closed_peak).factor
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        free = max(0.,factor*self.limit*basis/ask-sum(x.lots for x in positions))
        return min(tier*factor,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        # Retain the P35 pre-fill risk checks and apply the new effective ceiling.
        j.base.Book.annotate(self,minute,p,prior)
        ctx = self.info[minute]
        cost = p.entry_spread+2*self.slip+self.fee
        require(not j.prior.gate(self.protection,ctx,p.side,cost) and
                not veto(self.variant,ctx,p.side),"Entry veto bypassed")
        self.routes[minute] = j.branch(control.control.EXIT,ctx,p.side,cost)
        p.order_peak = self.closed_peak
        p.decision = size(self.model,ctx,p.side,cost,p.basis,p.order_peak)
        p.factor = p.decision.factor
        p.ceiling = self.limit*p.factor
        require(0<p.factor<=1 and p.gross<=p.ceiling+EPS and
                p.tier<=p.original_tier*p.factor+EPS,"Exposure or risk overrun")

    def finish(self,minute,event):
        super().finish(minute,event)
        t,p = self.ledger[-1],event[-1]
        t.update(parent=self.variant,sizing_mode=mode(self.model),**p.decision._asdict())


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = control.control.run(m,data,code,a,z,book_type=book_type,**opts)
    require(b.model==r["model"] and b.variant==parent(b.model) and b.name=="G15D4","Wrong strategy")
    r.update({k:sum(v==k for v in b.rejected.values())for k in REASONS})
    r.update(parent=b.variant,sizing_mode=mode(b.model),
             restored=sum(t["restored"]for t in b.ledger),
             trimmed=sum(t["factor"]<t["original_factor"]for t in b.ledger),
             adverse=sum(t["adverse"]for t in b.ledger),
             high_quality=sum(t["quality"]>=3 and not t["adverse"]for t in b.ledger))
    return r,b
