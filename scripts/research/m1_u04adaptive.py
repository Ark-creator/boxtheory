"""Offline volatility filtering, directional confirmation and capped U04 sizing."""
from pathlib import Path
from dataclasses import dataclass,replace
from itertools import product
import math
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import m1_exposure4 as base
from m1_exposure4 import ROOT,DAY,stamp,require,f
from m1_t01a import cap

DOC = ROOT/"docs/research/m1-u04adaptive-mt5-2026-12-27"
TIERS = ("P20","P35","P40")
EPS = 1.e-7


@dataclass(frozen=True)
class Policy:
    multiple: int
    strict: bool
    trigger: float
    distance: float
    omit: int=0


@dataclass(frozen=True)
class Context(f.Features):
    m5: int
    m15: int


RULES = {"U04":None}
for i,(mult,strict,(trigger,distance)) in enumerate(product((2,3,4),(False,True),
              ((1.25,1.5),(1.75,2.))),1):
    RULES[f"V{i:02d}"] = Policy(mult,strict,trigger,distance)


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def chosen():
    winner, = [r["model"] for r in read("selection") if r["selected"]=="True"]
    require(winner in RULES and winner!="U04","No frozen selection")
    return winner


def panel():
    return tuple(m+"-"+p for m in ("U04",chosen()) for p in TIERS)


def unpack(code):
    name,p = code.split("-")
    model = name[:3]
    require(p in TIERS and model in RULES,"Unknown model")
    policy = RULES[model]
    if name!=model:
        require(policy and name[3:] in tuple("D"+str(i) for i in range(1,7)),"Unknown removal")
        policy = replace(policy,omit=int(name[-1]))
    return policy,base.PROFILES[p]


def prepare(study):
    m,data = base.prepare(study)
    args,plans,meta = data["U04"]
    sides = study.model.body
    enriched = {}
    for j in plans:
        i,t = study.idx[j],int(m["time"][j])
        enriched[t] = Context(**vars(meta[t]),m5=int(sides[5][i]),m15=int(sides[15][i]))
    return m,{"U04":(args,plans,enriched)}


def gate(rule,ctx,side,cost):
    if rule.omit!=1 and ctx.atr+EPS<rule.multiple*cost:
        return "atr_cost"
    if rule.omit!=2 and (ctx.regime=="range" or ctx.ratio+EPS>=2.):
        return "condition"
    candles = (ctx.m5,ctx.m15 if side>0 else ctx.m30)
    if rule.omit!=3 and candles.count(side)<(2 if rule.strict else 1):
        return "confirmation"


def factor(rule,ctx,cost):
    if rule.omit!=4 and (ctx.atr+EPS<1.5*rule.multiple*cost or ctx.ratio>1.5+EPS):
        return .5
    return 1.


class Book(base.Book):
    @staticmethod
    def parse(code):
        return "U04",unpack(code)[1]

    def __init__(self,code,*args,**opts):
        self.policy_rule = r = unpack(code)[0]
        super().__init__(code,*args,gross_limit=6. if r and r.omit!=5 else None,**opts)
        self.trail = bool(r and r.omit!=6)
        self.moves = []

    def entry_guard(self,minute,plan,bid,ask):
        if self.policy_rule:
            why = gate(self.policy_rule,self.info[minute],plan.side,ask-bid+2*self.slip+self.fee)
            if why:
                return why
        return super().entry_guard(minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if not self.policy_rule:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*base.scale(self.profile,raw)
        ctx = self.info[minute]
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        tier *= factor(self.policy_rule,ctx,spread+2*self.slip+self.fee)
        if not self.limit:
            return tier
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return cap(tier,basis,ask,sum(t.lots for t in positions),unit)

    def wants_trail(self,opened):
        return self.trail

    def manage(self,minute,bid,ask):
        if not self.trail or self.managed_at==minute:
            return
        self.managed_at = minute
        r = self.policy_rule
        for p in self.active:
            if not self.wants_trail(p.opened):
                continue
            s = p.side
            mark = bid if s==1 else ask
            if minute<=p.opened or s*(mark-p.entry)+EPS<r.trigger*p.risk:
                continue
            atr = self.atr(minute)
            require(math.isfinite(atr) and atr>0,"Invalid closed ATR")
            stop = s*math.floor((s*mark-r.distance*atr)*100+1e-9)/100
            if (s*(stop-p.stop)>EPS and s*(stop-p.entry)+EPS>=self.slip+self.fee
                    and min(s*(mark-stop),s*(p.target-mark))>=.20-EPS):
                self.moves.append(dict(opened=stamp(p.opened),moved=stamp(minute),side=s,
                    old=p.stop,new=stop,atr=atr,price=mark,entry=p.entry,target=p.target))
                p.stop = stop
                self.trail_updates += 1


def run(m,data,code,a,z,*,book_type=Book,**opts):
    row,b = base.run(m,data,code,a,z,book_type=book_type,**opts)
    require(not b.limit or row["peak_gross"]<=6+EPS,"Cap exceeded")
    require(len(b.moves)==b.trail_updates and all(t["side"]*(t["sl"]-t["original_sl"])>=-EPS
          for t in b.ledger),"Stop loosened")
    row.update(model=code.split("-")[0],trail_updates=b.trail_updates,trail_exits=b.trailing_exits,
               skipped_atr=b.skips["atr_cost"],skipped_market=b.skips["condition"],
               skipped_side=b.skips["confirmation"])
    return row,b
