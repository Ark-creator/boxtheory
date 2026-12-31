"""Thirty predeclared MT5 gold experiments. Signal inputs end before the entry minute."""
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_m1_history import DAY, require
from m1_execution_study import ExecutionBook, Momentum, EPS, selections
from m1_lab_features import LabFeatures
from m1_refine import completed
from m1_setups import window


@dataclass(frozen=True)
class Model(Momentum):
    family: str = "Control"
    description: str = ""
    adaptive: bool = False
    ratchet: str = ""


LABELS = [
    "15m trend sweep", "60m trend sweep", "15m H4 sweep",
    "30m sweep with M5 body", "Confirmed 15m sweep", "30m sweep near SMA",
    "20m compression break", "10m compression break", "20m H4 break with M5",
    "Expanding range with M5", "30m break with M5 and M15", "Compression retest",
    "Early mix 05–09", "Middle mix 09–14", "Later mix 14–19",
    "Rotate by session", "First half-hour break", "Rotation with adaptive exits",
    "E06 single position", "E06 adds at 1R", "E06 adds at 0.25R",
    "E06 cover costs at 1.5R", "E06 trail from 2R", "Breakout adds and trail",
    "Directional or range", "Three market states", "Volatility switch",
    "Directional E06", "Range sweeps with E06", "Regime mix and trail"
]
FAMILIES = ("Sweep","Expansion","Session","Management","Regime")
MODELS = [
    Model("Trial07",description="Original 4R control"),
    Model("Momentum09",momentum=3,add_r=.5,description="Confirmed momentum"),
    Model("E06",momentum=3,add_r=.5,description="Adaptive bracket",adaptive=True),
    Model("E09",momentum=3,add_r=.5,description="Later momentum")
]
for n, title in enumerate(LABELS, 1):
    MODELS.append(Model(f"L{n:02d}",momentum=3,add_r={20:1.,21:.25,24:1.}.get(n,.5),
                        family=FAMILIES[(n-1)//6],description=title,
                        adaptive=18<=n<=24 or n>=28,
                        ratchet="cover" if n==22 else "trail" if n in (23,24,30) else ""))


def regime(f):
    m, i = f.m, f.i
    # Pad the first element so that tr[x] describes candle x.
    prev = np.r_[m["close"][0], m["close"][:-1]]
    tr = np.maximum(m["high"],prev) - np.minimum(m["low"],prev)
    before10 = window(tr,10).mean(axis=1)[i-11]
    before40 = window(tr,40).mean(axis=1)[i-51]
    compressed = before10 <= .80*before40+EPS
    expanded = tr[i-1]+EPS >= 1.5*before10
    high_vol = f.atr+EPS >= 1.25*window(tr,60).mean(axis=1)[i-74]
    path = window(np.abs(m["close"]-prev),30).sum(axis=1)[i-30]
    ratio = np.divide(abs(f.c-m["close"][i-31]),path,out=np.zeros(len(i)),where=path>0)
    return compressed, expanded, high_vol, ratio >= .35-EPS, ratio <= .15+EPS


def sweep(f, length, direction, *, ma=False):
    lo, hi = f.bounds(f.m,f.i-1,length)
    s = np.sign(f.c-f.o).astype(int)
    level = np.where(s>0,lo,hi)
    touch = np.where(s>0,f.lo,f.hi)
    width = f.hi-f.lo
    valid = ((s!=0) & (s==direction) & (s*(level-touch)+EPS >= .05*f.atr)
             & (s*(f.c-level)+EPS >= .10*f.atr) & (s*(f.o-touch)+EPS >= .25*width)
             & (s*(f.c-touch)+EPS >= .5*width))
    if ma:
        nearest = np.minimum.reduce([abs(touch-f.avg(f.m,f.i,n)) for n in (25,50,100,200)])
        valid &= nearest <= .30*f.atr+EPS
    return f.build(np.where(valid,s,0),level,period=2)


def break_plan(f, bounds, side, valid, period=3):
    level = np.where(side==1,bounds[1],bounds[0])
    tail = np.where(side==1,f.hi-f.c,f.c-f.lo)
    accepted = (valid & (side!=0) & (side*(f.c-level)+EPS >= .10*f.atr)
                & (side*(f.c-f.o)+EPS >= .60*f.atr) & (tail <= .25*(f.hi-f.lo)+EPS))
    return f.build(np.where(accepted,side,0),level,period=period)


def following(f, source, retest=False):
    # A plan at i-1 originated on i-2. Candle i-1 is now complete.
    side = np.zeros(len(f.i),int)
    level = np.zeros(len(f.i))
    idx = np.full(len(f.m), -1, dtype=int)
    idx[f.i] = np.arange(len(f.i))
    for j,p in source.items():
        if j+1 >= len(idx) or idx[j+1]<0 or f.m["time"][j+1]-f.m["time"][j]!=60:
            continue
        x, s = idx[j+1], p.side
        if f.trend[x] != s:
            continue
        if retest:
            touch = f.lo[x] if s>0 else f.hi[x]
            valid = abs(touch-p.level) <= .25*f.atr[x]+EPS and s*(f.c[x]-p.level)>0
        else:
            valid = s*(f.c[x]-(f.ph[x] if s>0 else f.pl[x]))>0
        if valid:
            side[x], level[x] = s, p.level
    return f.build(side,level,period=3 if retest else 2)


def opening_break(f):
    minute = f.m["time"][f.i] % DAY // 60
    since = minute - np.where(f.early,300,np.where(f.london,540,840))
    start = f.i-since
    # Only compute the range for rows where all 30 minutes predate the impulse.
    # A shortened day's missing opening band cannot be reconstructed.
    ready = (since>=31) & (start>=0)
    a = np.flatnonzero(ready)
    ready[a] &= f.m["time"][f.i[a]] - f.m["time"][start[a]] == since[a]*60
    a = np.flatnonzero(ready)
    lo,hi = np.zeros(len(f.i)), np.zeros(len(f.i))
    lo[a],hi[a] = f.bounds(f.m, start[a]+30,30)
    return break_plan(f,(lo,hi),f.trend,ready,period=4)

def compose(study):
    controls,_ = selections(study)
    f = LabFeatures(study.f.bars)
    m, i = f.m, f.i
    require(np.array_equal(study.f.m,m), "Inconsistent feature indexing")
    require(len(i)==840*len(np.unique(m['time']//DAY)), "Incomplete laboratory session")
    require(not set(controls["Momentum09"]).difference(i), "Base signal outside lab history")
    compressed, expanded, volatile, trend, ranging = regime(f)
    middle = ~(trend | ranging)
    def body(n):
        o,_,_,c = completed(f,n)
        return np.sign(c-o).astype(int)
    five,fifteen = body(5),body(15)
    def channel(n,gate,side=None,period=3):
        return break_plan(f,f.bounds(m,i-1,n),f.trend if side is None else side,gate,period)
    def filtered(source,mask):
        use = np.zeros(len(m),bool)
        use[i] = mask
        return {j:p for j,p in source.items() if use[j]}

    core = controls["Momentum09"]
    out = {key:controls[key] for key in ("Trial07","Momentum09","E06","E09")}
    out["L01"] = sweep(f,15,f.trend)
    out["L02"] = sweep(f,60,f.trend)
    out["L03"] = sweep(f,15,f.four)
    out["L04"] = sweep(f,30,five)
    out["L05"] = following(f,out["L01"])
    out["L06"] = sweep(f,30,f.four,ma=True)
    out["L07"] = channel(20,compressed)
    out["L08"] = channel(10,compressed)
    out["L09"] = channel(20,compressed & (five==f.four),f.four)
    out["L10"] = channel(20,expanded & (five==f.trend))
    out["L11"] = channel(30,(five==f.trend) & (fifteen==f.trend))
    out["L12"] = following(f,out["L07"],retest=True)
    mixed = out["L10"] | out["L01"]
    for n,mask in enumerate((f.early,f.london,f.new_york),13):
        out[f"L{n}"] = filtered(mixed,mask)
    out["L16"] = (filtered(out["L04"],f.early) | filtered(out["L07"],f.london)
                  | filtered(out["L11"],f.new_york))
    out["L17"] = opening_break(f)
    out["L18"] = (filtered(out["L03"],f.early) | filtered(out["L10"],f.london)
                  | filtered(core,f.new_york))
    for n in range(19,24):
        out[f"L{n}"] = core
    out["L24"] = channel(10,~f.early,period=5) | core
    out["L25"] = filtered(out["L10"],trend) | filtered(out["L04"],ranging)
    out["L26"] = (filtered(out["L11"],trend) | filtered(out["L03"],ranging)
                  | filtered(out["L01"],middle))
    out["L27"] = filtered(out["L10"],volatile) | filtered(out["L02"],~volatile)
    out["L28"] = filtered(core,trend)
    out["L29"] = filtered(core,~ranging) | filtered(out["L04"],ranging)
    out["L30"] = (filtered(out["L11"],trend & volatile) | filtered(out["L07"],trend & ~volatile)
                  | filtered(out["L04"],ranging) | filtered(core,middle))
    hot = set(map(int,m["time"][i[f.hi-f.lo+EPS >= 1.5*f.atr]]))
    require(list(out)==[c.name for c in MODELS], "Wrong trial list")
    return out, hot


class LabBook(ExecutionBook):
    """Use the prior sizing and quote engine. Only the declared policies change."""
    def __init__(self, case, cost=1, proxy=None, *, clock=None, hot=()):
        super().__init__(case,cost,proxy,clock=clock,hot=hot)
        if case.adaptive:
            self.code = "E06"
        self.trail = bool(case.ratchet)

    def entry_guard(self,minute,plan,bid,ask):
        if self.case.name=="L19" and self.active:
            return "solo"
        if self.case.name=="L24" and plan.period==5 and not self.active:
            return "addition_only"
        return super().entry_guard(minute,plan,bid,ask)

    def finish(self,minute,event):
        # A stop exactly covering modeled exit costs may net a few binary
        # rounding units either side of zero. It cannot trip a daily halt.
        losses = self.losses
        super().finish(minute,event)
        trade = self.ledger[-1]
        if abs(trade["usd"]) <= 1e-8:
            self.losses = losses
            self.balance -= trade["usd"]
            trade.update(usd=0., r=0., realized_pct=0.)

    def manage(self, minute, bid, ask):
        if not self.trail:
            return
        # ManagedBook calls this after price and time exits at the minute open.
        # Continue to measure R from the original stop throughout the trade.
        for p in self.active:
            side = p.side
            quote = bid if side==1 else ask
            gain = side*(quote-p.entry)
            cover = self.case.ratchet=="cover"
            if minute<=p.opened or gain+EPS < (1.5 if cover else 2.)*p.risk:
                continue
            if cover:
                distance = math.ceil((self.slip+self.fee)*100-EPS)/100
                stop = round(p.entry+side*distance,2)
            else:
                stop = side*math.floor(100*(side*quote-1.5*p.risk)+EPS)/100
            room = min(side*(quote-stop),side*(p.target-quote))
            if room+EPS>=.20 and side*(stop-p.stop)>EPS:
                p.stop = stop
                self.trail_updates += 1
