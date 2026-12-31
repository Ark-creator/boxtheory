"""Offline entry filters over the unchanged E03Q, UE48 and U04 execution engines."""
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import NamedTuple

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_ueadaptive as original
from m1_ueadaptive import DAY, EPS, ROOT, j, require, stamp

DOC = ROOT/"docs/research/m1-levelentry-mt5-2026-12-29"
BENCH = ("E03Q","U04","UE48")
NEW = tuple(f"LE{i:02}" for i in range(1,7))
PARENTS = {**{k:k for k in BENCH}, **dict.fromkeys(NEW[:5],"E03Q"), "LE06":"UE48"}
LIMITS = {name:original.LIMITS[base] for name,base in PARENTS.items()}


def parent(name):
    return PARENTS[name]


def panel():
    return tuple(k+"-P35" for k in (*BENCH,*NEW))


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


class Levels(NamedTuple):
    signal_side: int
    support: float
    resistance: float
    sweep: bool
    false_break: bool
    rejection: bool
    opposing: bool
    session: str
    pre_low: float
    pre_high: float
    session_ok: bool


@dataclass(frozen=True)
class Context(original.entry.Context):
    levels: Levels


def patterns(bars, level, side, atr):
    """Measure wick and close behavior from a fixed level, mirrored for shorts."""
    if side*(bars["close"][-1]-level)+EPS < .10*atr:
        return False,False,False
    # Distances are positive on the side that favors the entry.
    wick = side*(bars["low" if side==1 else "high"]-level)
    op = side*(bars["open"]-level)
    cl = side*(bars["close"]-level)
    sweep = any(w<=-.05*atr+EPS and min(o,c)>=-EPS for w,o,c in zip(wick,op,cl))
    failed = min(cl[:-1])<=-.05*atr+EPS
    reject = any(abs(w)<=.20*atr+EPS and min(o,c)-w+EPS>=.25*atr and c>=-EPS
                 for w,o,c in zip(wick,op,cl))
    return bool(sweep),bool(failed),bool(reject)


def features(m,i,plan,ctx,ranges):
    minute = int(m["time"][i])
    hour = minute%DAY//3600
    require(9<=hour<19 and i>=35 and minute-int(m["time"][i-35])==35*60,"Incomplete M1 input")
    first,last = (9,12) if hour<12 else (12,15) if hour<15 else (15,19)
    start = minute//DAY*DAY+first*3600
    if start not in ranges:
        left,right = m["time"].searchsorted([start-3600,start])
        require(right-left==60 and right<=i and m["time"][left]==start-3600 and
                m["time"][right-1]==start-60, "Incomplete pre-session range")
        ranges[start] = float(m["low"][left:right].min()),float(m["high"][left:right].max())
    low,high = ranges[start]
    floor = float(m["low"][i-35:i-5].min())
    roof = float(m["high"][i-35:i-5].max())
    s = int(plan.side)
    event = m[i-5:i]
    require(s in (-1,1) and plan.atr>0 and ctx.last_close==event["close"][-1],"Setup alignment")
    a,b = (floor,roof) if s==1 else (roof,floor)
    positive = patterns(event,a,s,plan.atr)
    opposing = any(patterns(event,b,-s,plan.atr))
    confirm = s*ctx.body>EPS
    flags = tuple(v and confirm for v in positive)
    last_price = ctx.last_close
    outside = last_price>high if s==1 else last_price<low
    inside = low<=last_price<=high and s*(last_price-(low+high)*.5)>EPS
    session_ok = bool(outside or (inside and confirm and s in (ctx.m5,ctx.m15)))
    return Levels(s,floor,roof,*flags,opposing,f"{first:02}-{last:02}",low,high,session_ok)


def prepare(study):
    m,group = original.prepare(study)
    _,plans,info = group["U04"]
    ranges = {}
    for i,plan in plans.items():
        minute = int(m["time"][i])
        ctx = info[minute]
        info[minute] = Context(**vars(ctx),levels=features(m,i,plan,ctx,ranges))
    return m,group


def accepts(name,f):
    if name in BENCH:
        return True
    if name=="LE04":
        return f.session_ok
    if f.opposing:
        return False
    if name in ("LE05","LE06"):
        return f.session_ok or f.sweep or f.false_break or f.rejection
    return {"LE01":f.sweep,"LE02":f.false_break,"LE03":f.rejection}[name]


class Book(original.Book):
    def __init__(self,code,*args,test_name=None,**opts):
        super().__init__(code,*args,**opts)
        self.test_name = test_name or self.name
        self.filtered = set()
        require(parent(self.test_name)==self.name, "Incorrect parent")

    def entry_guard(self,minute,plan,bid,ask):
        f = self.info[minute].levels
        require(plan.side==f.signal_side,"Direction changed")
        if not accepts(self.test_name,f):
            self.filtered.add(minute)
            return "entry_filter"
        return super().entry_guard(minute,plan,bid,ask)

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        f = self.info[t["opened"]].levels
        require(t["side"]==f.signal_side and accepts(self.test_name,f),"Filtered trade filled")
        t.update(**f._asdict())


def run(m,data,code,a,z,*,book_type=Book,**opts):
    require(code in panel(),"Unexpected account")
    name = code.split("-")[0]
    r,b = original.run(m,data,parent(name)+"-P35",a,z,book_type=book_type,test_name=name,**opts)
    require(b.test_name==name and b.limit==LIMITS[name],"Exposure setting changed")
    r.update(model=name,code=code,parent=parent(name),filtered=len(b.filtered),
             confirmed=sum(t["sweep"] or t["false_break"] or t["rejection"] for t in b.ledger))
    return r,b
