"""Describe later entries in the capped parent books once flat above a threshold."""
from pathlib import Path
import sys
from statistics import median

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_frontier import FrontierBook, run, DAY
from m1_frontier_protect import (save, pace, DEST, prepare, sim, engine, EXT_END,
                                 EXT_START, fit_inputs, require, PARENTS)


class Observe(FrontierBook):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.checkpoints = {}

    def finish(self,minute,event):
        super().finish(minute,event)
        if not self.active:
            for threshold in (.50,.75):
                if self.balance>=self.opening*(1+threshold/100)-1e-8:
                    self.checkpoints.setdefault((minute//DAY,threshold),(minute,len(self.ledger),self.balance))


def main():
    sim.init()
    old = fit_inputs()[0]
    full = ("base",prepare(engine(sim.SOURCE.bars,EXT_END)),EXT_START,EXT_END)
    groups,details = [],[]
    refs = {(r["phase"],r["code"]):r for file in ("development","recheck") for r in pace.read(file,DEST)
            if r.get("cost","1")=="1"}
    for phase,data,a,z in (old,full):
        for code in PARENTS:
            base,b = run(*data,code,a,z,book_type=Observe)
            require(base["net"]==float(refs[phase,code]["net"]),"Parent result")
            for level,suffix in ((.5,"A"),(.75,"B")):
                records = []
                for (day,threshold),(at,index,cash) in b.checkpoints.items():
                    if level!=threshold:
                        continue
                    tail = [r for r in b.ledger[index:] if r["opened"]//DAY==day]
                    require(all(t["opened"]>=at for t in tail),"Trade before flat time")
                    records.append(dict(code=code,phase=phase,threshold=threshold,flat=pace.stamp(at),
                                    balance=round(cash,6),later_trades=len(tail),
                                    later_net=round(sum(t["usd"] for t in tail),6)))
                details.extend(records)
                active = [r for r in records if r["later_trades"]]
                net = [t["later_net"] for t in active]
                delta = float(refs[phase,code+suffix]["net"])-base["net"]
                groups.append(dict(code=code,phase=phase,threshold=level,dates_reached=len(records),
                             traded_again=len(net),trades=sum(r["later_trades"] for r in active),
                             positive=sum(x>0 for x in net),negative=sum(x<0 for x in net),
                             later_net=round(sum(net),6),median_later=round(median(net),6) if net else "",
                             rerun_net_change=round(delta,6)))
    save("later-entries",details)
    save("later-summary",groups)
    direct = []
    for c in ("U01","T01","U01A","T01A","U01B"):
        for cost in sim.COSTS:
            after = ""
            for r in pace.read("windows",DEST):
                if ((r["code"],r["cost"],r["period"],r["months"])==(c,cost,"full","2")
                        and r["start"]>=after):
                    direct.append(r)
                    after = r["end_exclusive"]
    require(len(direct)==50,"Disjoint starts")
    save("disjoint",direct)


if __name__=="__main__":
    main()
