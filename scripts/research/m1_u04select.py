"""Offline test of U04 trade selection against the two midday controls."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_ueadaptive as base
import m1_levelentry as levels
from m1_levelentry_hours import restrict
from m1_ueadaptive import DAY, EPS, ROOT, j, require, stamp

DOC = ROOT/"docs/research/m1-u04select-mt5-2026-12-29"
BENCH = ("E03Q","UE48")
NEW = tuple(p+s for s in ("Only","Fixed","Switch","Cap") for p in ("E","U"))
LIMITS = {n:(4. if n.startswith("E") else 4.8) for n in (*BENCH,*NEW)}


def panel():
    return tuple(name+"-P35" for name in (*BENCH,*NEW))


def parent(name):
    require(name in LIMITS,"Unexpected selection account")
    return "E03Q" if name.startswith("E") else "UE48"


def mode(name):
    return "control" if name in BENCH else name[1:]


def prepare(study):
    # Drop only new proposals. Every minute is still used for position management.
    return restrict(levels.prepare(study),"12-15")


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def selected(name,strong,basis,peak):
    setting = mode(name)
    if setting=="Cap":
        return True
    if not strong:
        return False
    if setting=="Fixed":
        return True
    return setting=="Switch" and 1.-basis/peak+EPS<.02


def decision(name,strong,ctx,side,cost,basis,peak):
    d = base.decide(parent(name),ctx,side,cost,basis,peak)
    if not selected(name,strong,basis,peak):
        return d
    if mode(name)=="Fixed":
        return d._replace(route="attack")
    return d._replace(route="attack",factor=1.,ceiling=LIMITS[name],brake=1.)


class Book(base.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unexpected selection profile")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        name = code.split("-")[0]
        super().__init__(parent(name)+"-P35",*args,**opts)
        self.test_name = name
        self.filtered = set()
        if mode(name)=="Cap":
            self.trail = False
        require(self.limit==LIMITS[name],"Invalid gross ceiling")

    def entry_guard(self,minute,plan,bid,ask):
        f = self.info[minute].levels
        require(f.session!="12-15" and f.signal_side==plan.side,"Session or side changed")
        strong = minute in self.strong
        if mode(self.test_name)=="Only" and not strong:
            self.filtered.add(minute)
            return "unconfirmed"
        basis = min(self.balance,self.equity(bid,ask))
        if selected(self.test_name,strong,basis,self.closed_peak):
            # U04 enters through the underlying P35 guards, including the daily limit.
            return j.base.Book.entry_guard(self,minute,plan,bid,ask)
        return super().entry_guard(minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if basis<=0:
            return 0.
        if mode(self.test_name) not in ("Switch","Cap") or not selected(
                self.test_name,minute in self.strong,basis,self.closed_peak):
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        # Keep U04's pullback discount. Apply the gross cap after P35 scaling.
        raw = j.f.old.RobustBook.budget(self,minute)
        tier = raw*j.base.scale(self.profile,raw)
        ctx = self.info[minute]
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS<8*spread:
            tier *= .5
        free = max(0.,self.limit*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(tier,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        j.base.Book.annotate(self,minute,p,prior)
        ctx = self.info[minute]
        cost = p.entry_spread+2*self.slip+self.fee
        p.order_peak = self.closed_peak
        d = decision(self.test_name,p.strong,ctx,p.side,cost,p.basis,p.order_peak)
        p.selected = selected(self.test_name,p.strong,p.basis,p.order_peak)
        if not p.selected:
            require(not j.prior.gate(base.quality.BASE_RULE,ctx,p.side,cost)
                    and not base.entry.veto("E03",ctx,p.side),"Parent filter bypassed")
        self.tickets[minute] = d
        self.routes[minute] = j.branch(base.original.EXIT,ctx,p.side,cost)
        p.factor,p.ceiling = d.factor,d.ceiling
        require(p.gross<=p.ceiling+EPS and p.ceiling<=self.limit+EPS and
                0<d.factor<=1 and p.tier<=p.original_tier*d.factor+EPS,"Ceiling or risk overrun")

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        t.update(selected=bool(event[-1].selected),**self.info[t["opened"]].levels._asdict())


def run(m,data,code,a,z,*,book_type=Book,**opts):
    require(code in panel(),"Unknown selection test")
    r,b = base.original.old.run(m,data,code,a,z,book_type=book_type,**opts)
    name,tr = b.test_name,b.ledger
    require(name==r["model"] and b.name==parent(name) and len(b.moves)==b.trail_updates,
            "Account or stop mismatch")
    require(all(t["trail_eligible"]==(t["route"]!="attack") and
                t["selected"]==selected(name,t["strong"],t["basis"],t["order_peak"]) and
                (not t["selected"] or not t["trail_eligible"]) and
                (mode(name)!="Only" or t["strong"]) and t["session"]!="12-15"
                for t in tr),"Policy changed after entry")
    r.update(parent=b.name,policy=mode(name),filtered=len(b.filtered),
             strong_count=sum(t["strong"] for t in tr),selected=sum(t["selected"] for t in tr),
             selected_net=round(sum(t["usd"] for t in tr if t["selected"]),6),
             attacks=sum(t["route"]=="attack" for t in tr),
             eligible=sum(t["trail_eligible"] for t in tr))
    return r,b
