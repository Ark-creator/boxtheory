"""T01A with adaptive stop budgets and the original 6x order-time notional limit."""
import m1_exposure4 as exposure
from m1_exposure4 import DAY, ROOT, stamp, require, prepare, f, scale, guard
from m1_frontier_protect import Protected

DOC = ROOT/"docs/research/m1-t01a-mt5-2026-12-27"
BASE = ("T01A",)
PROFILES = {k:v for k,v in exposure.PROFILES.items() if k.startswith("P")}
CODES = tuple(f"T01A-{k}" for k in PROFILES)


def unpack(code):
    require(code in CODES,"Unknown T01A profile")
    return "T01A",PROFILES[code.split("-")[1]]


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def cap(tier,basis,ask,held,unit):
    if basis<=0:
        return 0.
    free = max(0.,6*basis/ask-held)
    return min(tier,100*free*unit/basis)


class Book(exposure.Book,Protected):
    @staticmethod
    def parse(code):
        return "T01",unpack(code)[1]

    def __init__(self,*args,**kw):
        super().__init__(*args,rule="A",**kw)
        require(self.limit==6 and self.bits==18 and self.rule=="A","Wrong strategy")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        # Scale raw stop risk first. Multiplying the already capped tier
        # would silently raise the 6x gross position limit as well.
        raw = f.old.RobustBook.budget(self,minute)
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return cap(raw*scale(self.profile,raw),basis,ask,sum(p.lots for p in positions),unit)


def run(m,data,code,start,end,**opts):
    row,b = exposure.run(m,data,code,start,end,book_type=Book,**opts)
    require(row["peak_gross"]<=6.0000001 and not b.trail_updates,"T01A protection mismatch")
    return dict(row,model="T01A"),b
