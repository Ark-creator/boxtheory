"""Offline U04, G15 and G15D4 combination. Classify completed candles at submission."""
from dataclasses import dataclass,replace
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04shield as prior
from m1_u04shield import ROOT,base,EPS,require,stamp,DAY,TIERS,f,confirmations

DOC = ROOT/"docs/research/m1-u04blend-mt5-2026-12-27"
BENCH = ("U04","G15","G15D4")
BRANCHES = ("drive","swing","shock","mixed")


@dataclass(frozen=True)
class Policy:
    cut: float
    votes: int
    swing: float
    mixed: int
    trigger: float = 1.75
    distance: float = 2.
    omit: int = 0


@dataclass(frozen=True)
class SizingOnly(Policy):
    """J17 follow-up. Outside RULES, so the original selection stays frozen."""


@dataclass(frozen=True)
class AdaptiveExit(Policy):
    """J18 diagnostic. Keep capped U04 sizing and allow J12's adaptive exits."""


@dataclass(frozen=True)
class Context(prior.prior.Context):
    fast: float
    earlier: float
    last_tr: float


RULES = dict.fromkeys(BENCH)
for i,params in enumerate(product((.15,.25),(0,1),(2.5,3.5),(1,2)),1):
    RULES[f"J{i:02d}"] = Policy(*params)


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def chosen():
    pick, = [r["model"] for r in read("selection") if r["selected"]=="True"]
    require(pick in RULES and pick.startswith("J"),"Frozen model")
    return pick


def panel():
    return tuple(m+"-"+p for m in (*BENCH,chosen()) for p in TIERS)


def unpack(code):
    name,p = code.split("-")
    if name in BENCH:
        return prior.unpack(code)
    if name=="J17" and p=="P35":
        return SizingOnly(.25,0,3.5,2),base.PROFILES[p]
    if name=="J18" and p=="P35":
        return AdaptiveExit(.25,0,3.5,2),base.PROFILES[p]
    require(p in TIERS and name.startswith("J") and name[:3] in RULES,"Unknown policy")
    r = RULES[name[:3]]
    if len(name)>3:
        require(name[3:] in ("D1","D2","D3","D4"),"Unknown removal")
        r = replace(r,omit=int(name[-1]))
    return r,base.PROFILES[p]


def features(m,j,ctx):
    def efficiency(delta):
        den = float(np.abs(delta).sum())
        return float(delta.sum())/den if den>EPS else 0.
    require(j>=31 and int(m["time"][j])-int(m["time"][j-31])==1860,"Incomplete M1 context")
    close = m["close"]
    moves = np.diff(close[j-31:j])
    tr = max(m["high"][j-1],close[j-2])-min(m["low"][j-1],close[j-2])
    return Context(**vars(ctx),fast=efficiency(moves[-10:]),earlier=efficiency(moves[:-10]),last_tr=float(tr))


def prepare(study):
    m,data = prior.prepare(study)
    _,plans,meta = data["U04"]
    for j in plans:
        t = int(m["time"][j])
        meta[t] = features(m,j,meta[t])
    return m,data


def branch(r,ctx,side,cost):
    if r.omit==1:
        return "cap"
    if ctx.ratio>1.5+EPS or ctx.last_tr+EPS>=2.4*ctx.atr:
        return "shock"
    if side*ctx.efficiency+EPS>=r.cut and side*ctx.fast>EPS:
        return "drive"
    turn = side*ctx.earlier<=-.20+EPS and side*ctx.fast+EPS>=.20
    chop = ctx.turns>=10 and abs(ctx.efficiency)<=.20+EPS
    if r.omit!=4 and ctx.atr+EPS>=r.swing*cost and (turn or chop):
        return "swing"
    return "mixed"


def gate(r,ctx,side,cost):
    if not isinstance(r,Policy):
        return prior.gate(r,ctx,side,cost) if r else None
    if r.omit==1 or isinstance(r,(SizingOnly,AdaptiveExit)):
        return
    if ctx.atr+EPS<2*cost:
        return "atr_cost"
    if ctx.ratio+EPS>=2.:
        return "condition"
    label = branch(r,ctx,side,cost)
    if confirmations(ctx,side)<dict(shock=2,drive=r.votes,swing=0,mixed=r.mixed)[label]:
        return "confirmation"


def weight(r,ctx,side,cost,basis,peak):
    if not isinstance(r,Policy):
        return prior.weight(r,ctx,side,cost,basis,peak) if r else 1.
    if r.omit==1 or isinstance(r,AdaptiveExit):
        return 1.
    label = branch(r,ctx,side,cost)
    if isinstance(r,SizingOnly):
        weak = confirmations(ctx,side)<2
        multiplier = 1.
        if ctx.atr+EPS<3*cost or (label=="mixed" and weak):
            multiplier = .75
        if label=="shock" or ctx.atr+EPS<2*cost or (label=="swing" and weak):
            multiplier = .5
        return multiplier*(.5 if basis<=.96*peak+EPS else 1.)
    noisy = label=="shock" or ctx.atr+EPS<3*cost
    weak = label in ("swing","mixed") and confirmations(ctx,side)<2
    loss = basis<=.96*peak+EPS
    return .5**(int(noisy)+int(weak)+int(loss))


def trailing(r,label):
    if isinstance(r,SizingOnly):
        return label in ("swing","shock")
    return r.omit not in (1,2) and (r.omit==3 or label!="drive")


class Book(prior.Book):
    @staticmethod
    def parse(code):
        return "U04",unpack(code)[1]

    def __init__(self,code,*args,**opts):
        rule,p = unpack(code)
        self.blend = rule if isinstance(rule,Policy) else None
        self.routes = {}
        super().__init__("U04-"+p.name if self.blend else code,*args,**opts)
        if self.blend:
            self.limit = 4.
            self.protection = self.policy_rule = rule
            self.trail = rule.omit not in (1,2)

    def entry_guard(self,minute,plan,bid,ask):
        if not self.blend:
            return super().entry_guard(minute,plan,bid,ask)
        why = gate(self.blend,self.info[minute],plan.side,ask-bid+2*self.slip+self.fee)
        return why or base.Book.entry_guard(self,minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if not self.blend:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis<=0:
            return 0.
        ctx = self.info[minute]
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        factor = weight(self.blend,ctx,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        free = max(0.,factor*self.limit*basis/ask-sum(x.lots for x in positions))
        return min(tier*factor,100*free*unit/basis)

    def annotate(self,minute,p,positions):
        if not self.blend:
            return super().annotate(minute,p,positions)
        base.Book.annotate(self,minute,p,positions)
        ctx,cost = self.info[minute],p.entry_spread+2*self.slip+self.fee
        require(not gate(self.blend,ctx,p.side,cost),"Rejected order")
        self.routes[minute] = branch(self.blend,ctx,p.side,cost)
        p.order_peak = self.closed_peak
        p.factor = weight(self.blend,ctx,p.side,cost,p.basis,p.order_peak)
        p.ceiling = p.factor*self.limit
        require(p.gross<=p.ceiling+EPS and p.tier<=p.original_tier*p.factor+EPS,"Adaptive cap")

    def wants_trail(self,opened):
        if self.blend:
            return trailing(self.blend,self.routes[opened])
        return super().wants_trail(opened)

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        ctx = self.info[t["opened"]]
        t.update(branch=self.routes.get(t["opened"],"reference"),fast=ctx.fast,earlier=ctx.earlier,
                 last_tr=ctx.last_tr,trail_eligible=self.wants_trail(t["opened"]))


def breakdown(tr):
    out = {}
    for tag in BRANCHES:
        part = [t for t in tr if t["branch"]==tag]
        out[tag+"_trades"] = len(part)
        out[tag+"_net"] = round(sum(t["usd"]for t in part),6)
    return out


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = prior.run(m,data,code,a,z,book_type=book_type,**opts)
    r.update(breakdown(b.ledger))
    if b.blend and b.blend.omit!=1:
        require(sum(r[tag+"_trades"]for tag in BRANCHES)==len(b.ledger) and
               abs(sum(r[tag+"_net"]for tag in BRANCHES)-r["net"])<1e-5 and
               all(t["trail_eligible"] or t["sl"]==t["original_sl"]for t in b.ledger),"Branch ledger")
    return r,b
