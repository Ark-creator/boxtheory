"""Cost-conscious ESwitch follow-up. Uses only the original E03Q trading hours and ceiling."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04select as primary
from m1_u04select import prepare, require, stamp, base, DAY, EPS, j, ROOT

DOC = primary.DOC/"guard"
BENCH = ("E03Q","ESwitch")
NEW = ("EGuard","EHalf")
LIMITS = dict.fromkeys((*BENCH,*NEW),4.)


def parent(name):
    require(name in LIMITS,"Unknown account")
    return "E03Q"


def panel():
    return tuple(name+"-P35" for name in LIMITS)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def allowed(ctx,cost,basis,peak,strong):
    return bool(strong and 1-basis/peak+EPS<.02 and ctx.atr+EPS>=3*cost and
                ctx.ratio<=1.5+EPS and ctx.last_tr+EPS<2.4*ctx.atr)


def restored(name,d):
    factor = .5*(1+d.factor) if name=="EHalf" else 1.
    return d._replace(route="attack",factor=factor,ceiling=4.*factor)


class Book(primary.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unexpected follow-up")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        super().__init__(code if code.split("-")[0] in BENCH else "E03Q-P35",*args,**opts)
        self.test_name = code.split("-")[0]

    def entry_guard(self,minute,plan,bid,ask):
        if self.test_name in BENCH:
            return super().entry_guard(minute,plan,bid,ask)
        return base.Book.entry_guard(self,minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if self.test_name in BENCH:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        ctx = self.info[minute]
        cost = spread+2*self.slip+self.fee
        if basis<=0 or not allowed(ctx,cost,basis,self.closed_peak,minute in self.strong):
            return base.Book.sizing(self,minute,side,quote,ask,spread,stop,basis,positions)
        d = restored(self.test_name,base.decide("E03Q",ctx,side,cost,basis,self.closed_peak))
        raw = j.f.old.RobustBook.budget(self,minute)
        tier = raw*j.base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS<8*spread:
            tier *= .5
        free = max(0.,d.ceiling*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(tier*d.factor,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        if self.test_name in BENCH:
            return super().annotate(minute,p,prior)
        # Reconstruct the E03Q decision using the pre-fill prices and account.
        j.base.Book.annotate(self,minute,p,prior)
        ctx = self.info[minute]
        cost = p.entry_spread+2*self.slip+self.fee
        p.order_peak = self.closed_peak
        require(not j.prior.gate(base.quality.BASE_RULE,ctx,p.side,cost)
                and not base.entry.veto("E03",ctx,p.side),"Parent veto bypassed")
        d = base.decide("E03Q",ctx,p.side,cost,p.basis,p.order_peak)
        p.selected = allowed(ctx,cost,p.basis,p.order_peak,p.strong)
        if p.selected:
            d = restored(self.test_name,d)
        self.tickets[minute] = d
        self.routes[minute] = j.branch(base.original.EXIT,ctx,p.side,cost)
        p.factor,p.ceiling = d.factor,d.ceiling
        require(p.gross<=d.ceiling+EPS and d.ceiling<=4.+EPS and
                0<d.factor<=1 and p.tier<=p.original_tier*d.factor+EPS,"Size overrun")


def run(m,data,code,a,z,*,book_type=Book,**opts):
    require(code in panel(),"Unknown follow-up")
    r,b = base.original.old.run(m,data,code,a,z,book_type=book_type,**opts)
    tr = b.ledger
    require(r["model"]==b.test_name and b.name=="E03Q" and b.limit==4. and
            len(b.moves)==b.trail_updates and all(t["trail_eligible"]!=t["selected"] and
            (not t["selected"] or t["strong"]) and t["session"]!="12-15" for t in tr),
            "Unexpected decision, session or stop")
    r.update(parent=b.name,policy=b.test_name,filtered=len(b.filtered),
             strong_count=sum(t["strong"] for t in tr),selected=sum(t["selected"] for t in tr),
             selected_net=round(sum(t["usd"] for t in tr if t["selected"]),6),
             attacks=sum(t["route"]=="attack" for t in tr),eligible=sum(t["trail_eligible"] for t in tr))
    return r,b
