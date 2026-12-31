"""Offline F120/A120 switch using closed bars and the current decision quote."""
from dataclasses import dataclass
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_j18size as old
from m1_j18size import ROOT,EPS,DAY,require,stamp,j
from m1_climate_signals import _classify
from m1_u04adaptive import Context as CandleContext
from m1_hybrid import features as directional_features

DOC = ROOT/"docs/research/m1-faswitch-mt5-2026-12-27"
BENCH = ("F120","A120","J18")
PRIMARY = ("M12","M48")
DIAG = ("D1","D2","D3")
MAX = {k:4. if k=="J18" else 4.8 if k=="M48" else 12. for k in (*BENCH,*PRIMARY,*DIAG)}
BREAKOUT = 23


def panel():
    return tuple(k+"-P35"for k in MAX)


def read(name):
    return j.f.pace.read(name,DOC)


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


@dataclass(frozen=True)
class Context(j.Context):
    body: float


def breakout_plans(study):
    f,body = study.f,study.model.body
    s = f.trend
    low,high = f.bounds(f.m,f.i-1,30)
    level = np.where(s==1,high,low)
    tail = np.where(s==1,f.hi-f.c,f.c-f.lo)
    mask = ((s!=0)&(body[5]==s)&(body[15]==s)&(s*(f.c-level)>0)&
            (s*(f.c-f.o)+EPS>=.4*f.atr)&(tail<=.25*(f.hi-f.lo)+EPS))
    return f.build(np.where(mask,s,0),level,period=BREAKOUT)


def prepare(study):
    m,data = old.prepare(study)
    args,base,meta = data["U04"]
    plans = dict(base)
    info = {int(m["time"][i]):Context(**vars(meta[int(m["time"][i])]),
            body=float(m["close"][i-1]-m["open"][i-1])) for i in base}
    regime,ratio = _classify(study.f)
    bodies = study.model.body
    for i,p in breakout_plans(study).items():
        if i in base:
            continue
        x = study.idx[i]
        raw = CandleContext(str(regime[x]),float(ratio[x]),"breakout",float(p.atr),
                                int(bodies[30][x]),int(bodies[5][x]),int(bodies[15][x]))
        ctx = j.features(m,i,directional_features(m,i,raw))
        if p.side*ctx.efficiency+EPS<.20:
            continue
        minute = int(m["time"][i])
        plans[i] = p
        info[minute] = Context(**vars(ctx),body=float(m["close"][i-1]-m["open"][i-1]))
    # The legacy strong flag set can contain unused minutes. A new breakout
    # must not inherit a high-risk tier from a different, discarded proposal.
    added = {int(m["time"][i]) for i in plans.keys()-base.keys()}
    remain = set(args[3])-added
    extended = ((*args[:3],remain,args[4]),dict(sorted(plans.items())),info)
    return m,{"U04":extended,"original":(args,base,info)}


def gate(ctx,cost):
    if ctx.atr+EPS<1.5*cost:
        return "atr_cost"
    if ctx.ratio+EPS>=2.:
        return "condition"


def setting(name,rule,ctx,side,cost,basis,peak):
    limit = MAX[name]
    if name in BENCH:
        return old.ceiling(rule,limit,ctx,side,cost,basis,peak),"reference"
    if basis<=.96*peak+EPS or ctx.ratio>1.5+EPS or ctx.last_tr+EPS>=2.4*ctx.atr:
        return 2.,"guard"
    a = old.ceiling(rule,limit,ctx,side,cost,basis,peak)
    if ctx.kind=="breakout":
        return a,"trend"
    if (ctx.turns>=10 and abs(ctx.efficiency)<=.20+EPS and
            ctx.atr+EPS>=3*cost and ctx.body*side>0):
        return (a if name=="D2" else limit),"swing"
    return a,"adaptive"


def trail(pattern,branch,name):
    if name!="D3":
        policy = {"guard":(1.,1.25),"trend":(2.,2.5),"swing":(1.25,1.5)}
        if pattern in policy:
            return policy[pattern]
    return None if branch=="drive" else (1.75,2.)


class Book(old.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unknown profile")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        require(code in panel(),"Invalid account")
        self.name = code.split("-")[0]
        self.switch = self.name not in BENCH
        super().__init__("F120-P35" if self.switch else code,*args,**opts)
        self.patterns = {}
        if self.switch:
            self.rule = old.chosen()
            self.limit = MAX[self.name]

    def decision(self,minute,side,cost,basis,peak):
        return setting(self.name,self.rule,self.info[minute],side,cost,basis,peak)

    def entry_guard(self,minute,plan,bid,ask):
        if self.switch:
            why = gate(self.info[minute],ask-bid+2*self.slip+self.fee)
            if why:
                return why
        return super().entry_guard(minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if not self.switch:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis<=0:
            return 0.
        nominal = j.Book.sizing(self,minute,side,quote,ask,spread,stop,basis,positions)
        cap,_ = self.decision(minute,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        free = max(0.,cap*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(nominal,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        j.Book.annotate(self,minute,p,prior)
        cost = p.entry_spread+2*self.slip+self.fee
        p.ceiling,p.pattern = self.decision(minute,p.side,cost,p.basis,p.order_peak)
        self.patterns[minute] = p.pattern
        require(not self.switch or not gate(self.info[minute],cost),"Gate")
        require(p.gross<=p.ceiling+EPS and p.factor==1.,"Gross limit")

    def stop_policy(self,opened):
        return trail(self.patterns[opened],self.routes[opened],self.name)

    def wants_trail(self,opened):
        return self.stop_policy(opened) is not None

    def manage(self,minute,bid,ask):
        if self.managed_at==minute:
            return
        self.managed_at = minute
        for p in self.active:
            rule = self.stop_policy(p.opened)
            if not rule or minute<=p.opened:
                continue
            trigger,distance = rule
            side = p.side
            mark = bid if side==1 else ask
            if side*(mark-p.entry)+EPS<trigger*p.risk:
                continue
            atr = self.atr(minute)
            require(math.isfinite(atr) and atr>0,"Closed ATR")
            stop = side*math.floor((side*mark-distance*atr)*100+1e-9)/100
            if (side*(stop-p.stop)>EPS and side*(stop-p.entry)+EPS>=self.slip+self.fee
                    and min(side*(mark-stop),side*(p.target-mark))>=.20-EPS):
                self.moves.append(dict(opened=stamp(p.opened),moved=stamp(minute),side=side,
                       old=p.stop,new=stop,atr=atr,price=mark,entry=p.entry,target=p.target,
                       trigger=trigger,distance=distance))
                p.stop = stop
                self.trail_updates += 1

    def finish(self,minute,event):
        super().finish(minute,event)
        p = event[-1]
        ctx = self.info[p.opened]
        self.ledger[-1].update(pattern=p.pattern,body=ctx.body,kind=ctx.kind)


def run(m,data,code,a,z,*,book_type=Book,**opts):
    if code.split("-")[0] in (*BENCH,"D1"):
        data = {"U04":data["original"]}
    r,b = old.run(m,data,code,a,z,book_type=book_type,**opts)
    tr = b.ledger
    r.update(breakouts=sum(t["period"]==BREAKOUT for t in tr),atr_rejects=b.skips["atr_cost"],
             ratio_rejects=b.skips["condition"])
    require(all((t["period"]==BREAKOUT)==(t["kind"]=="breakout") for t in tr),"Entry type")
    require(not any(t["strong"] and t["period"]==BREAKOUT for t in tr),"Breakout tier")
    return r,b
