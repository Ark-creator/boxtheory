"""Controlled exposure sweeps on archived MT5 gold. No broker access."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_qualitysize as control
import m1_g15exit as exits
import m1_entryguard as entries
from m1_qualitysize import j,prepare,REASONS,veto,DAY,EPS,stamp,ROOT,require

DOC = ROOT/"docs/research/m1-qexposure-mt5-2026-12-28"
BENCH = ("G15D4Q","E03Q","E02")
LEVELS = {"":4.,"X48":4.8,"X60":6.,"X80":8.,"C48":4.8}
FAMILIES = {p+s:p for p in BENCH for s in LEVELS}
NEW = tuple(k for k,p in FAMILIES.items()if k!=p)
PROTECTED = tuple(FAMILIES)
LIMITS = {k:LEVELS[k[len(p):]]for k,p in FAMILIES.items()}
RULES = {k:control.RULES[p]for k,p in FAMILIES.items()}


def parent(name):
    require(name in FAMILIES,"Unknown exposure test")
    return FAMILIES[name]


def mode(name):
    return name[len(parent(name)):] or "original"


def panel():
    return tuple(name+"-P35"for name in PROTECTED)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def ceiling(name,factor):
    require(0<factor<=1,"Bad risk factor")
    return min(8.*factor,4.8) if mode(name)=="C48" else LIMITS[name]*factor


def size(name,ctx,side,cost,basis,peak):
    return control.size(parent(name),ctx,side,cost,basis,peak)


class Book(control.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code in ("G15D4-P35","E03-P35","U04-P35"),"Unknown scenario or risk")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        require(code in panel(),"Unknown exposure code")
        name = code.split("-")[0]
        super().__init__(parent(name)+"-P35",*args,**opts)
        self.model = name
        self.limit = LIMITS[name]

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
        remaining = max(0.,ceiling(self.model,factor)*basis/ask-sum(p.lots for p in positions))
        return min(tier*factor,100*remaining*unit/basis)

    def annotate(self,minute,p,prior):
        j.base.Book.annotate(self,minute,p,prior)
        ctx = self.info[minute]
        cost = p.entry_spread+2*self.slip+self.fee
        require(not j.prior.gate(self.protection,ctx,p.side,cost) and
                not veto(self.variant,ctx,p.side),"Entry veto bypassed")
        self.routes[minute] = j.branch(exits.EXIT,ctx,p.side,cost)
        p.order_peak = self.closed_peak
        p.decision = size(self.model,ctx,p.side,cost,p.basis,p.order_peak)
        p.factor = p.decision.factor
        p.ceiling = ceiling(self.model,p.factor)
        require(p.gross<=p.ceiling+EPS and p.ceiling<=self.limit and
                p.tier<=p.original_tier*p.factor+EPS,"Exposure or risk overrun")

    def finish(self,minute,event):
        entries.Book.finish(self,minute,event)
        t,p = self.ledger[-1],event[-1]
        family = parent(self.model)
        t.update(parent=family,sizing_mode=control.mode(family),exposure_mode=mode(self.model),
                 **p.decision._asdict())


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = exits.run(m,data,code,a,z,book_type=book_type,**opts)
    family = parent(b.model)
    require(b.model==r["model"] and b.variant==control.parent(family) and
            b.name=="G15D4" and b.limit==LIMITS[b.model],"Wrong strategy")
    r.update({k:sum(v==k for v in b.rejected.values())for k in REASONS})
    r.update(parent=family,sizing_mode=control.mode(family),exposure_mode=mode(b.model),
        trimmed=sum(t["factor"]<t["original_factor"]for t in b.ledger),
        adverse=sum(t["adverse"]for t in b.ledger),
        high_quality=sum(t["quality"]>=3 and not t["adverse"]for t in b.ledger),
        over_original=sum(t["gross_at_order"]>4*t["factor"]+EPS for t in b.ledger),
        clipped=sum(mode(b.model)=="C48" and 8*t["factor"]>4.8+EPS for t in b.ledger))
    return r,b
