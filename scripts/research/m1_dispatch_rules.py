"""Pre-entry filters and bounded, single quote refreshes for offline S06 runs."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_short_rules import ShortBook
from m1_lab import require, DAY

FILTERS = {
    "S06":"Daily pause baseline", "F01":"Cost vs ATR", "F02":"Avoid choppy moves",
    "F03":"Avoid volatility spikes", "F04":"Skip large candles", "F05":"Above median activity",
    "F06":"M30 agrees", "F07":"Avoid stretched entries", "F08":"Cost and direction",
    "F09":"Volatility and distance", "F10":"All four conditions"
}
POLICIES = {"E0":"Original refresh", "E1":"Cancel changes", "E2":"Same or better price",
            "E3":"Half tolerance", "E4":"Double tolerance"}
EPS = 1e-9


def gates(m,i,plan,m30):
    """Only timestamp i and completed rows before i may be read."""
    require(i>=75 and m["time"][i]-m["time"][i-75]==4500 and
            m["time"][i]//DAY==m["time"][i-75]//DAY,"Incomplete market history")
    close = m["close"][i-75:i]
    last = close[-1]
    tr = (np.maximum(m["high"][i-74:i],close[:-1])-
          np.minimum(m["low"][i-74:i],close[:-1]))
    path = float(np.abs(np.diff(close[-31:])).sum())
    atr = plan.atr
    require(atr>0 and min(tr)>=0 and plan.side in (-1,1),"Invalid signal")
    cost = .49<=.25*atr+EPS
    directional = path>EPS and abs(last-close[-31])+EPS>=.15*path
    calm = tr[-14:].mean()<=1.5*tr[:-14].mean()+EPS
    size = m["high"][i-1]-m["low"][i-1]+EPS<1.5*atr
    active = m["tick_volume"][i-1]>=np.median(m["tick_volume"][i-31:i-1])
    distance = plan.side*(last-close[-26:-1].mean())<=3*atr+EPS
    flags = (True,cost,directional,calm,size,active,m30==plan.side,distance,
             cost and directional,calm and distance,cost and directional and calm and distance)
    return {k for k,v in zip(FILTERS,flags,strict=True) if v}


class DispatchBook(ShortBook):
    def __init__(self,*args,policy="E0",**kwargs):
        super().__init__(*args,**kwargs)
        require(self.exp.code=="S06" and policy in POLICIES,"Unknown dispatch setup")
        self.policy = policy

    def select(self,minute,plan,close,bid,ask,times,first):
        if self.policy=="E0":
            return super().select(minute,plan,close,bid,ask,times,first)
        q,status = self.prepare(minute,plan,close,bid,ask,times,first,False)
        if status!="quote_changed" or self.active or self.policy=="E1":
            return q,status
        check = int(times[0])+self.pre
        j = int(times.searchsorted(check,side="right"))-1
        require(j>=0 and times[j]<=check,"Missing check price")
        delta = max(abs(bid[j]-bid[0]),abs(ask[j]-ask[0]))
        factor = {"E2":1.,"E3":.5,"E4":2.}[self.policy]
        if delta>factor*min(.10,.05*plan.atr)+EPS:
            return None,"outside_tolerance"
        executable = ask if plan.side>0 else bid
        if self.policy=="E2" and plan.side*(executable[j]-executable[0])>EPS:
            return None,"worse_quote"
        # Freeze a new order at the check instant, not at the last tick's time.
        observed = times[j:].copy()
        observed[0] = check
        saved,self.pre = self.pre,self.extra
        try:
            offset,status = self.prepare(minute,plan,close,bid[j:],ask[j:],observed,0,True)
        finally:
            self.pre = saved
        return (None if offset is None else offset+j),status
