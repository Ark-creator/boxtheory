"""Minute-open trailing stops on frozen MT5 gold S06 signals and P11/P12 sizing."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_lab import require
from m1_pace import PaceBook,S06,s
from m1_ratchet_entries import streams

EPS = 1e-9
MODELS = ("P11","P12")
ENTRIES = {"E0":"Original entries","E1":"Follow-through close","E2":"Midpoint retest",
           "E3":"Retest SELL breakouts","E4":"Strong close"}
TRAILS = {"T0":"Original stop","T1":"Cover costs at 1R","T2":"Step locks",
          "T3":"2 ATR after 1.5R","T4":"Late 1.5R trail","T5":"Three-bar swing"}
CASES = tuple((m,e,t) for m in MODELS for e in ENTRIES for t in TRAILS)


def prepare(study):
    f = study.f
    c,base,hot,strong,atr = s.features(study,{"L21":s.old.inputs(study)[0]["L21"]})["L21"]
    plans = streams(study,base)
    require(plans["E0"]==base and set(plans)==set(ENTRIES),"Invalid entry streams")
    out = {}
    for key,signals in plans.items():
        # Do not run breakout replacement a second time. Use the actual entry candle.
        flags = set()
        for i,plan in signals.items():
            j,side = study.idx[i],plan.side
            if (f.trend[j]==side and all(study.model.body[n][j]==side for n in (5,15,30))
                    and side*(f.c[j]-f.o[j])+EPS>=.5*f.atr[j]):
                flags.add(int(f.m["time"][i]))
        if key=="E0":
            require({int(f.m["time"][i]) for i in signals if int(f.m["time"][i]) in strong}==flags,
                    "Sizing flags changed")
        out[key] = (c,hot,flags,atr,f.m),signals
    return out


def candidate(style,p,mark,cost,atr=0.,edge=None):
    """Return a stop on the price grid. Positive signed distances indicate profit."""
    sgn = p.side
    gain = sgn*(mark-p.entry)
    risk = p.risk
    threshold = {"T1":1.,"T2":1.,"T3":1.5,"T4":2.,"T5":1.25}.get(style)
    if threshold is None or gain+EPS<threshold*risk:
        return None
    floor = sgn*p.entry+cost
    if style in ("T1","T2"):
        lock = 0.
        if style=="T2":
            lock = 2. if gain+EPS>=3*risk else 1. if gain+EPS>=2*risk else .5 if gain+EPS>=1.5*risk else 0.
        stop = math.ceil(100*(floor+lock*risk)-EPS)/100
    else:
        if style=="T3":
            raw = sgn*mark-2*atr
        elif style=="T4":
            raw = sgn*mark-1.5*risk
        else:
            raw = sgn*edge-.15*atr
        stop = math.floor(100*raw+EPS)/100
    return sgn*stop if stop+EPS>=floor else None


class RatchetBook(PaceBook):
    def __init__(self,case,c,hot,strong,atr,m,*,lag=False,log=False,trail_minutes=None,**opts):
        model,entry,style = case
        require(case in CASES,"Unknown trial")
        super().__init__(model,c,replace(S06,trail=style!="T0"),hot,strong,atr,**opts)
        self.style,self.m,self.lag,self.log = style,m,lag,log
        self.trail_minutes = trail_minutes
        self.changes = []
        self.rejected_updates = 0

    def manage(self,minute,bid,ask):
        if not self.trail or self.managed_at==minute:
            return
        self.managed_at = minute
        for p in self.active:
            if minute<=p.opened or (self.trail_minutes is not None and p.opened not in self.trail_minutes):
                continue
            side = p.side
            mark = bid if side>0 else ask
            atr,edge = 0.,None
            if self.style in ("T3","T5") and side*(mark-p.entry)+EPS>=1.25*p.risk:
                atr = self.atr(minute)
                if self.style=="T5":
                    i = int(self.m["time"].searchsorted(minute))
                    edge = float(self.m["low"][i-3:i].min() if side>0 else
                                 self.m["high"][i-3:i].max()+ask-bid)
            proposal = candidate(self.style,p,mark,self.slip+self.fee,atr,edge)
            if self.lag:
                # One minute in transit. Earlier scheduled changes can be rejected on arrival.
                waiting = getattr(p,"waiting_sl",None)
                p.waiting_sl = None
                if waiting is not None:
                    self.tighten(p,minute,mark,waiting)
                if proposal is not None and self.allowed(p,mark,proposal):
                    p.waiting_sl = proposal
            elif proposal is not None:
                self.tighten(p,minute,mark,proposal)

    @staticmethod
    def allowed(p,mark,stop):
        return p.side*(stop-p.stop)>EPS and min(p.side*(mark-stop),p.side*(p.target-mark))>=.20-EPS

    def tighten(self,p,minute,mark,stop):
        if not self.allowed(p,mark,stop):
            self.rejected_updates += 1
            return
        if self.log:
            self.changes.append(dict(opened=p.opened,minute=minute,side=p.side,mark=mark,
                                     previous=p.stop,new_sl=stop,entry=p.entry,initial_sl=p.original_sl,
                                     target=p.target))
        p.stop = stop
        self.trail_updates += 1
