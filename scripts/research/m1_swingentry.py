"""Closed-bar swing filters for offline MT5 quote and M1 replays."""
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_hybrid as prior
from m1_hybrid import ROOT,base,EPS,require,stamp,DAY,TIERS,route,breakdown,f

DOC = ROOT/"docs/research/m1-swingentry-mt5-2026-12-27"
BENCH = ("H01","H01D2")


@dataclass(frozen=True)
class Policy:
    mode: str
    chase: float
    cost: float
    omit: int = 0


@dataclass(frozen=True)
class Context(prior.Context):
    high: float
    low: float
    recent_high: float
    recent_low: float
    close: float
    impulse: float
    body: float
    location: float


RULES = dict.fromkeys(BENCH)
for i,settings in enumerate(product(("veto","close","room"),(1.,1.75),(.10,.16)),1):
    RULES[f"W{i:02d}"] = Policy(*settings)


def read(name):
    return f.pace.read(name,DOC)


def save(name,rows):
    f.pace.save(name,rows,DOC)


def chosen():
    pick, = [r["model"] for r in read("selection") if r["selected"]=="True"]
    require(pick in RULES and pick.startswith("W"),"Frozen model")
    return pick


def panel():
    return tuple(m+"-"+p for m in (*BENCH,chosen()) for p in TIERS)


def unpack(code):
    name,p = code.split("-")
    require(p in TIERS,"Unknown profile")
    if name in BENCH:
        return None,base.PROFILES[p]
    require(name[:3] in RULES and name.startswith("W"),"Unknown model")
    r = RULES[name[:3]]
    if len(name)>3:
        require(name[3:] in ("D1","D2","D3","D4"),"Unknown diagnostic")
        r = replace(r,omit=int(name[-1]))
    return r,base.PROFILES[p]


def features(m,j,ctx):
    require(j>=15 and int(m["time"][j])-int(m["time"][j-15])==900,"Missing swing candles")
    h,l,c = m["high"],m["low"],m["close"]
    width = h[j-1]-l[j-1]
    return Context(**vars(ctx),high=float(h[j-15:j-3].max()),low=float(l[j-15:j-3].min()),
        recent_high=float(h[j-3:j].max()),recent_low=float(l[j-3:j].min()),
        close=float(c[j-1]),impulse=float(c[j-1]-c[j-4]),body=float(c[j-1]-m["open"][j-1]),
        location=float((c[j-1]-l[j-1])/width) if width>EPS else .5)


def prepare(study):
    m,data = prior.prepare(study)
    args,plans,meta = data["U04"]
    for j in plans:
        t = int(m["time"][j])
        meta[t] = features(m,j,meta[t])
    return m,data


def gate(r,ctx,side,cost,distance):
    up = ctx.recent_high>ctx.high+EPS and ctx.close<=ctx.high+EPS
    down = ctx.recent_low<ctx.low-EPS and ctx.close>=ctx.low-EPS
    failed,support = (up,down) if side==1 else (down,up)
    if r.omit!=1 and failed:
        return "failed_break"
    if r.omit!=2 and not support:
        loc = ctx.location if side==1 else 1.-ctx.location
        room = (ctx.high-ctx.close) if side==1 else (ctx.close-ctx.low)
        if r.mode=="close" and (side*ctx.body<=EPS or loc+EPS<.70):
            return "weak_close"
        if r.mode=="room" and room+EPS<.5*ctx.atr:
            return "little_room"
    if r.omit!=3 and side*ctx.impulse>r.chase*ctx.atr+EPS:
        return "chase"
    if r.omit!=4 and cost>r.cost*distance+EPS:
        return "cost_distance"


class Book(prior.Book):
    @staticmethod
    def parse(code):
        # Parent constructors pass an internal V04 code for the capped book.
        if code.startswith("V04-"):
            return prior.Book.parse(code)
        return "U04",unpack(code)[1]

    def __init__(self,code,*args,**kw):
        self.entry_rule,profile = unpack(code)
        super().__init__("H01D2-"+profile.name if self.entry_rule else code,*args,**kw)

    def entry_guard(self,minute,plan,bid,ask):
        why = super().entry_guard(minute,plan,bid,ask)
        if why or self.entry_rule is None:
            return why
        prices = base.prices(plan,self.signal_close,bid,ask,self.rules.reward)
        if isinstance(prices,str):
            return prices
        quote,stop,_ = prices
        return gate(self.entry_rule,self.info[minute],plan.side,
                    ask-bid+2*self.slip+self.fee,abs(quote-stop))


def run(m,data,code,a,z,*,book_type=Book,**opts):
    row,b = prior.run(m,data,code,a,z,book_type=book_type,**opts)
    if b.entry_rule:
        require(not b.moves and not row["trend_trades"] and all(
            not t["trail_eligible"] and t["sl"]==t["original_sl"] for t in b.ledger),
            "Unexpected trend or moving stop")
    for name in ("failed_break","weak_close","little_room","chase","cost_distance"):
        row["skipped_"+name] = b.skips[name]+sum(q["gate"]==name for q in b.trace)
    return row,b
