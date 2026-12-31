"""Offline, closed-candle exposure experiment for the J18 strategy."""
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_j18size as old
from m1_j18size import j,EPS,DAY,ROOT,stamp,require

DOC = ROOT/"docs/research/m1-j18turn-mt5-2026-12-27"
BENCH = ("J18","F48","A120","F120")
ADAPT = ("T48","T120")
LIMITS = {"C04":4., "T48":4.8, "T120":12.}
RAISE = ("spike","turn","break")


@dataclass(frozen=True)
class Rule:
    mode: str
    minimum: float
    location: float


@dataclass(frozen=True)
class Context(j.Context):
    minute: int
    body: float
    location: float
    turn_up: bool
    turn_down: bool
    breach: int
    through: int
    spike_tr: float


RULES = {f"W{i:02d}":Rule(*args) for i,args in enumerate(product(
    ("turn","break","both"),(2.,3.),(.60,.75)),1)}


def panel():
    return tuple(name+"-P35" for name in (*BENCH,"C04",*ADAPT))


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def chosen():
    row, = [r for r in read("selection") if r["selected"]=="True"]
    pick = RULES[row["model"]]
    require(all(str(v)==row[k] for k,v in vars(pick).items()),"Changed setting")
    return pick


def features(m,i,ctx):
    require(i>=15 and int(m["time"][i])-int(m["time"][i-15])==900,"Missing minute")
    high,low,close = (m[k]for k in ("high","low","close"))
    hi,lo = max(high[i-3:i]),min(low[i-3:i])
    top,bottom = max(high[i-15:i-3]),min(low[i-15:i-3])
    c = close[i-1]
    def direction(h,l):
        return 1 if c>h else -1 if c<l else 0
    spike = max(max(high[k],close[k-1])-min(low[k],close[k-1]) for k in range(i-6,i-1))
    return Context(**vars(ctx),minute=int(m["time"][i]),body=float(c-m["open"][i-1]),
                   location=float((c-lo)/(hi-lo))if hi>lo else .5,
                   turn_up=bool(lo<=bottom<c),turn_down=bool(hi>=top>c),breach=direction(top,bottom),
                   through=direction(high[i-2],low[i-2]),spike_tr=float(spike))


def enrich(data):
    m,all_data = data
    args,plans,meta = all_data["U04"]
    enriched = {int(m["time"][i]):features(m,i,meta[int(m["time"][i])])for i in plans}
    return m,{"U04":(args,plans,enriched)}


def prepare(study):
    return enrich(j.prepare(study))


def setting(rule,limit,ctx,side,cost,basis,peak):
    if not isinstance(rule,Rule):
        return old.ceiling(rule,limit,ctx,side,cost,basis,peak),"reference"
    if (basis<=.96*peak+EPS or ctx.atr+EPS<1.5*cost or ctx.ratio>1.5+EPS
            or ctx.last_tr+EPS>=2.4*ctx.atr):
        return 2.,"protect"
    loc = ctx.location if side==1 else 1.-ctx.location
    if ctx.atr+EPS>=rule.minimum*cost and ctx.body*side>0 and loc+EPS>=rule.location:
        if ctx.spike_tr+EPS>=2.4*ctx.atr and ctx.through==side:
            return limit,"spike"
        if rule.mode!="break" and (ctx.turn_up if side==1 else ctx.turn_down):
            return limit,"turn"
        if rule.mode!="turn" and ctx.breach==ctx.m5==side:
            return limit,"break"
    return 4.,"normal"


def ceiling(*args):
    return setting(*args)[0]


class Book(j.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Invalid code")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,trial=None,**opts):
        require(code in panel(),"Invalid study account")
        name = code.split("-")[0]
        super().__init__("J18-P35",*args,**opts)
        self.rule = None
        if name in LIMITS:
            self.limit = LIMITS[name]
            self.rule = RULES[trial] if trial else chosen()
        else:
            require(trial is None,"Control changed")
            self.limit = 4. if name=="J18" else old.LIMITS[name[1:]]
            if name=="A120":
                self.rule = old.chosen()

    def decision(self,minute,side,cost,basis,peak):
        return setting(self.rule,self.limit,self.info[minute],side,cost,basis,peak)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        nominal = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if self.rule is None or basis<=0:
            return nominal
        cap,_ = self.decision(minute,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        free = max(0.,cap*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(nominal,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        p.ceiling,p.pattern = self.decision(minute,p.side,p.entry_spread+2*self.slip+self.fee,
                                            p.basis,p.order_peak)
        require(p.gross<=p.ceiling+EPS and p.factor==1.,"Order capacity")

    def finish(self,minute,event):
        super().finish(minute,event)
        p = event[-1]
        ctx = self.info[p.opened]
        self.ledger[-1].update(pattern=p.pattern,location=ctx.location,spike_tr=ctx.spike_tr,
                               turn_up=ctx.turn_up,turn_down=ctx.turn_down,
                               through=ctx.through,breach=ctx.breach,body=ctx.body)


def run(m,data,code,a,z,*,book_type=Book,**opts):
    r,b = old.run(m,data,code,a,z,book_type=book_type,**opts)
    r.update(boosted=sum(t["ceiling"]>4 and b.rule is not None for t in b.ledger),
             confirmed=sum(t["pattern"] in RAISE for t in b.ledger))
    return r,b
