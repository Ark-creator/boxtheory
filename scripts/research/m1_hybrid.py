"""Offline U04/V04 branch choice using only completed bars and the decision quote."""
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import numpy as np
import m1_u04adaptive as prior
from m1_u04adaptive import base,ROOT,DAY,stamp,require,TIERS,EPS,f,cap

DOC = ROOT/"docs/research/m1-hybrid-mt5-2026-12-27"
BENCH = ("U04","V04")


@dataclass(frozen=True)
class Policy:
    minimum: float
    rapid: float
    cutoff: float
    trailing: str
    disable: str = ""


@dataclass(frozen=True)
class Context(prior.Context):
    efficiency: float
    turns: int


RULES = dict.fromkeys(BENCH)
for i,((floor,high),cutoff,trail) in enumerate(product(((2.,3.5),(3.,5.),(4.,6.)),
                                            (.25,.40),("trend","swing")),1):
    RULES[f"H{i:02d}"] = Policy(floor,high,cutoff,trail)


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def chosen():
    pick, = [r["model"] for r in read("selection") if r["selected"]=="True"]
    require(pick in RULES and pick.startswith("H"),"Frozen model")
    return pick


def panel():
    return tuple(m+"-"+p for m in (*BENCH,chosen()) for p in TIERS)


def unpack(code):
    name,p = code.split("-")
    require(p in TIERS and name[:3] in RULES,"Unknown strategy")
    r = RULES[name[:3]]
    if len(name)>3:
        mode = name[3:]
        require(r and mode in ("D1","D2","D3","D4"),"Unknown diagnostic")
        if mode in ("D1","D2"):
            r = replace(r,disable="swing" if mode=="D1" else "trend")
        else:
            r = replace(r,trailing="all" if mode=="D3" else "none")
    return r,base.PROFILES[p]


def features(m,j,ctx):
    require(j>=31 and int(m["time"][j])-int(m["time"][j-31])==31*60,"Context history")
    moves = np.diff(m["close"][j-31:j])
    path = float(np.abs(moves).sum())
    efficiency = float(moves.sum())/path if path>EPS else 0.
    turns = int(np.count_nonzero(moves[:-1]*moves[1:]<0))
    return Context(**vars(ctx),efficiency=efficiency,turns=turns)


def prepare(study):
    m,data = prior.prepare(study)
    args,plans,context = data["U04"]
    enriched = {}
    for j in plans:
        t = int(m["time"][j])
        enriched[t] = features(m,j,context[t])
    return m,{"U04":(args,plans,enriched)}


def route(r,ctx,side,cost):
    if ctx.atr+EPS<r.minimum*cost:
        return "atr_cost"
    if ctx.ratio+EPS>=2.:
        return "condition"
    if ctx.turns>=10 and abs(ctx.efficiency)<=r.cutoff+EPS and ctx.atr+EPS>=r.rapid*cost:
        branch = "swing"
    elif side*ctx.efficiency+EPS>=.20:
        if side not in (ctx.m5,ctx.m15 if side==1 else ctx.m30):
            return "confirmation"
        branch = "trend"
    else:
        return "condition"
    return "disabled" if r.disable==branch else branch


class Book(prior.Book):
    @staticmethod
    def parse(code):
        return "U04",unpack(code)[1]

    def __init__(self,code,*args,**kw):
        self.hybrid,profile = unpack(code)
        self.routes = {}
        # V04 supplies the existing gross limit, stop logic and ordinary U04 tiers.
        super().__init__("V04-"+profile.name if self.hybrid else code,*args,**kw)

    def entry_guard(self,minute,plan,bid,ask):
        if not self.hybrid:
            return super().entry_guard(minute,plan,bid,ask)
        branch = route(self.hybrid,self.info[minute],plan.side,ask-bid+2*self.slip+self.fee)
        if branch not in ("swing","trend"):
            return branch
        return base.Book.entry_guard(self,minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if not self.hybrid:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        ctx = self.info[minute]
        cost = spread+2*self.slip+self.fee
        branch = route(self.hybrid,ctx,side,cost)
        require(branch in ("trend","swing"),"Sizing rejected trade")
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        if branch=="trend":
            tier *= prior.factor(self.policy_rule,ctx,cost)
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return cap(tier,basis,ask,sum(x.lots for x in positions),unit)

    def annotate(self,minute,p,prior_positions):
        super().annotate(minute,p,prior_positions)
        if self.hybrid:
            label = route(self.hybrid,self.info[minute],p.side,p.entry_spread+2*self.slip+self.fee)
            require(label in ("swing","trend"),"No branch at submission")
            self.routes[minute] = label

    def wants_trail(self,opened):
        if self.hybrid:
            return self.hybrid.trailing in ("all",self.routes[opened])
        return super().wants_trail(opened)

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        ctx = self.info[t["opened"]]
        t.update(branch=self.routes[t["opened"]] if self.hybrid else "reference",
                 efficiency=ctx.efficiency,turns=ctx.turns,entry_atr=ctx.atr,
                 trail_eligible=self.wants_trail(t["opened"]))


def breakdown(tr):
    out = {}
    for tag in ("swing","trend"):
        part = [t for t in tr if t["branch"]==tag]
        out[tag+"_trades"] = len(part)
        out[tag+"_net"] = round(sum(t["usd"] for t in part),6)
    return out


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = prior.run(m,data,code,a,z,book_type=book_type,**opts)
    r.update(breakdown(b.ledger))
    if b.hybrid:
        require(r["swing_trades"]+r["trend_trades"]==r["trades"] and
                abs(r["swing_net"]+r["trend_net"]-r["net"])<1.e-5 and
                all(t["trail_eligible"] or t["sl"]==t["original_sl"] for t in b.ledger),"Branch audit")
    return r,b
