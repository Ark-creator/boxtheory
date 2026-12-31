"""Short-period controls using the existing adaptive M1 gold book."""
from dataclasses import replace
from pathlib import Path
import math
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_adaptive_rules import AdaptiveBook, Experiment, EXPERIMENTS
from m1_lab import DAY, require


def variant(n,label,adaptive=True,losses=True,trail=False):
    return Experiment(f"S{n:02}",label,"retest",adaptive,losses,True,True,trail)


CASES = (EXPERIMENTS[2],
         replace(EXPERIMENTS[10],code="L10",description="L21 R10 · full controls"),
         replace(EXPERIMENTS[10],code="W10",description="WF1 R10 · monthly selection"),
         variant(1,"2% with limits",False,False),
         variant(2,"2% with loss reductions",False),
         variant(3,"Adaptive size, original exits"),
         variant(4,"1.5% normal risk"),
         variant(5,"Reset losses each day"),
         variant(6,"Pause after +1% day"),
         variant(7,"Pause after +1.5% week"),
         variant(8,"Weekly gain and loss pauses"),
         variant(9,"Cover costs at 1R",trail=True),
         variant(10,"Cap targets at 2R"))
BY_CODE = {e.code:e for e in CASES}
CONTROLS = {"R02":("L21","R02"),"L10":("L21","R10"),"W10":("WF1","R10")}


class ShortBook(AdaptiveBook):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.week = None
        self.week_open = self.initial
        self.week_pause = self.day_pause = False

    def step(self,minute,*args,**kwargs):
        day = minute//DAY
        week = (day+3)//7    # day zero is Thursday
        if day!=self.day:
            self.day_pause = False
            if self.exp.code=="S05":
                self.streak = 0
        if week!=self.week:
            self.week,self.week_open,self.week_pause = week,self.balance,False
        return super().step(minute,*args,**kwargs)

    def budget(self,minute):
        if self.exp.code=="S04" and not self.streak and minute not in self.strong:
            return 1.5
        return super().budget(minute)

    def entry_guard(self,minute,plan,bid,ask):
        if self.day_pause or self.week_pause:
            return "paused"
        # The adaptive engine may change the target on each new signal.
        # Set the tighter cap before it validates the bracket and sizes the order.
        if self.exp.code=="S10":
            self.rules = replace(self.rules,reward=2.)
        return super().entry_guard(minute,plan,bid,ask)

    def manage(self,minute,bid,ask):
        if self.exp.code!="S09":
            return super().manage(minute,bid,ask)
        if self.managed_at==minute:
            return
        self.managed_at = minute
        for p in self.active:
            s = p.side
            mark = bid if s==1 else ask
            if p.opened>=minute or s*(mark-p.entry)<p.risk-1e-9:
                continue
            stop = s*math.ceil(100*(s*p.entry+self.slip+self.fee)-1e-9)/100
            if s*(stop-p.stop)>1e-9 and min(s*(mark-stop),s*(p.target-mark))>=.20-1e-9:
                p.stop = stop
                self.trail_updates += 1

    def finish(self,minute,event):
        super().finish(minute,event)
        if self.active:
            return
        code = self.exp.code
        if code=="S06" and self.balance>=self.opening*1.01-1e-8:
            self.day_pause = True
        if code in ("S07","S08") and (self.balance>=self.week_open*1.015-1e-8 or
                                     (code=="S08" and self.balance<=self.week_open*.98+1e-8)):
            self.week_pause = True
        require(self.week_open>0,"No starting balance")
