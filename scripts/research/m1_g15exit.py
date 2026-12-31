"""G15D4 protection with optional J18 exits and a 4.8x ceiling. Offline only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_j18size as old
import m1_j18guard as guard
from m1_j18size import j,prepare,stamp,DAY,EPS,ROOT,require

DOC = ROOT/"docs/research/m1-g15exit-mt5-2026-12-28"
BENCH = ("G15D4","J18","F48","U04")
NEW = ("GJ4","G48","GJ48")
PROTECTED = ("G15D4",*NEW)
SELECTIVE = ("GJ4","GJ48","J18","F48")
LIMITS = dict(G15D4=4.,J18=4.,F48=4.8,U04=None,GJ4=4.,G48=4.8,GJ48=4.8)
EXIT = j.unpack("J18-P35")[0]


def panel():
    return tuple(name+"-P35"for name in (*BENCH,*NEW))


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def reference(name):
    return guard if name=="G15D4" else old


class Book(j.Book):
    @staticmethod
    def parse(code):
        require(code in panel(),"Unknown strategy or risk level")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        self.parse(code)
        self.name = code.split("-")[0]
        parent = "G15D4" if self.name in PROTECTED else "J18" if self.name=="F48" else self.name
        super().__init__(parent+"-P35",*args,**opts)
        self.limit = LIMITS[self.name]
        self.rule = None
        if self.name in PROTECTED:
            require(self.protection==j.prior.unpack("G15D4-P35")[0] and self.trail,"Changed protection")
            require((self.policy_rule.trigger,self.policy_rule.distance)==(EXIT.trigger,EXIT.distance),"Exit settings")

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        if self.name in PROTECTED:
            cost = p.entry_spread+2*self.slip+self.fee
            self.routes[minute] = j.branch(EXIT,self.info[minute],p.side,cost)
            require(p.ceiling==p.factor*self.limit and p.gross<=p.ceiling+EPS,"Protected size")

    def wants_trail(self,opened):
        if self.name in SELECTIVE:
            return j.trailing(EXIT,self.routes[opened])
        return self.trail


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = old.run(m,data,code,a,z,book_type=book_type,**opts)
    tr = b.ledger
    require(len(b.moves)==b.trail_updates and all(
        t["trail_eligible"]==(b.name!="U04" and (b.name not in SELECTIVE or t["branch"]!="drive"))
        for t in tr),"Trail eligibility")
    r.update(discounted=sum(t["factor"]<1. for t in tr),
             eligible=sum(t["trail_eligible"] for t in tr),
             drives=sum(t["branch"]=="drive" for t in tr))
    return r,b
