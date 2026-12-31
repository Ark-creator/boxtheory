"""Offline paired entry refinements with delayed order handling from the frontier study."""
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_frontier as f
from m1_frontier_protect import Protected
from m1_lab import DAY, ROOT, require, stamp
from replay_m1_swing import prices

DOC = ROOT/"docs/research/m1-stability-mt5-2026-12-27"
BASE = ("S06","P12","U04","T01A","U01B")
PARENTS = dict(J="T01A",K="U01B")
DESC = ("Unchanged model","No EMA pullbacks","Strong EMA pullbacks only",
        "Minimum 1.5 net reward/risk","Minimum 2 net reward/risk",
        "Cost under 20% of ATR","Full M5 pause after a loss",
        "Strong only after two daily losses","Avoid extended moves",
        "Directional breakout confirmation","Cost under 12.5% of stop distance",
        "Minimum 1.5 net reward/risk after loss","Half size above 20% of ATR")
CODES = (*BASE,*(f"{c}{i:02d}" for c in PARENTS for i in range(1,len(DESC))))
EPS = 1e-8


def parent(code):
    require(code in CODES,"Unknown strategy")
    return code if code in BASE else PARENTS[code[0]]


def number(code):
    return 0 if code in BASE else int(code[1:])


def save(name,rows):
    f.pace.save(name,rows,DOC)


def read(name):
    return f.pace.read(name,DOC)


def focus():
    picks = [r["code"] for r in read("selection") if r["selected"]=="True"]
    require([c[0] for c in picks]==list(PARENTS),"Select one per family first")
    return (*BASE,*picks)


def panel():
    # K06 improved both full 2026 and the July restart after selection.
    return tuple(dict.fromkeys((*focus(),"K06")))


@dataclass(frozen=True)
class Context(f.Features):
    distance: float
    efficiency: float


def features(m,i,ctx):
    require(i>=25 and m["time"][i]-m["time"][i-25]==1500,"Missing feature history")
    c = m["close"][i-25:i]
    path = np.abs(np.diff(c[-16:])).sum()
    return Context(**vars(ctx),distance=float(c[-1]-c.mean()),
                   efficiency=float((c[-1]-c[-16])/path) if path else 0.)


def prepare(study):
    m,data = f.prepare(study)
    _,plans,meta = data["U01"]
    enriched = {int(m["time"][i]):features(m,i,meta[int(m["time"][i])]) for i in plans}
    return m,{k:(*data[k][:2],enriched) for k in ("U01","T01","S06","P12","U04")}


def reject(n,ctx,side,period,strong,streak,losses,spread,bracket):
    if n in (1,2) and period==21 and (n==1 or not strong):
        return "pullback"
    if n==5 and spread+.27>.20*ctx.atr+EPS:
        return "cost_atr"
    if n==7 and losses>=2 and not strong:
        return "daily_losses"
    if n==8 and side*ctx.distance>2.5*ctx.atr+EPS:
        return "extended"
    if n==9 and period==1 and side*ctx.efficiency+EPS<.20:
        return "direction"
    if not isinstance(bracket,str):
        quote,stop,target = bracket
        d = abs(quote-stop)
        if n==10 and spread+.27>d/8+EPS:
            return "cost_stop"
        if n in (3,4) or (n==11 and streak):
            if abs(target-quote)-.27+EPS < (2 if n==4 else 1.5)*(d+.27):
                return "reward"


class EntryBook(Protected):
    def __init__(self,*args,test,**opts):
        super().__init__(*args,**opts)
        self.test = test

    def entry_guard(self,minute,plan,bid,ask):
        if self.test==6 and self.previous_loss is not None and minute<(self.previous_loss//300+2)*300:
            return "m5_pause"
        bracket = prices(plan,self.signal_close,bid,ask,self.rules.reward)
        reason = reject(self.test,self.info[minute],plan.side,plan.period,minute in self.strong,
                        self.streak,self.losses,ask-bid,bracket)
        return reason or super().entry_guard(minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        tier = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if self.test==12 and spread+.27>.20*self.info[minute].atr+EPS:
            tier *= .50
        return tier


def options(code):
    c = parent(code)
    if c in PARENTS.values():
        return c[:3],dict(rule=c[3],test=number(code),book_type=EntryBook)
    return c,{}


def run(data,code,a,z,**opts):
    c,kw = options(code)
    r,b = f.run(*data,c,a,z,**kw,**opts)
    tr = b.ledger
    require(abs(sum(t["usd"] for t in tr)-r["net"])<=1e-5,"Unsettled cash")
    if kw:
        require(all(t["gross_at_order"]<=6+EPS for t in tr),"Gross exposure")
    if b.clock:
        filled = {q["minute"]:q for q in b.requests if q["status"]=="filled"}
        require(len(filled)==len(tr),"Quote fills")
        for t in tr:
            order = filled[stamp(t["opened"])]
            require(t["lots"]==order["lots"] and order["arrival_ms"]==t["entry_ms"] and
                    order["decision_ms"]<=order["send_ms"]<=t["entry_ms"] and
                    t["entry"]==order["fill"],"Order not frozen")
    return dict(r,code=code,parent=parent(code),cost_usd=round(sum(t["friction"] for t in tr),6),
                peak_gross=round(max((t["gross_at_order"] for t in tr),default=0),6)),b
