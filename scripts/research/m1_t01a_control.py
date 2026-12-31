"""Exploratory control for the T01A comparison. Apply its 6x cap to U04."""
from pathlib import Path
import sys
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))

import m1_exposure4 as e
import m1_exposure4_study as paired
import m1_t01a_quotes as q
from m1_limits_rules import volume
from m1_t01a import cap,PROFILES,save,read,require,stamp,f


class U04Capped(e.Book):
    def __init__(self,code,*args,**opts):
        super().__init__(code,*args,gross_limit=6.,**opts)
        require(self.variant==4 and self.limit==6,"U04 cap")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*e.scale(self.profile,raw)
        ctx = self.info[minute]
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return cap(tier,basis,ask,sum(p.lots for p in positions),unit)

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        ask = p.entry-p.side*self.slip+(p.entry_spread if p.side<0 else 0.)
        ctx = self.info[minute]
        tier = p.original_tier
        if ctx.kind=="pullback" and ctx.atr+f.EPS<8*p.entry_spread:
            tier /= 2.
        unit = abs(p.entry-p.original_sl)+self.slip+self.fee
        cash = min(p.basis*tier/100,unit*(6*p.basis/ask-sum(x.lots for x in prior)))
        require(volume(cash,unit)==p.lots,"Lot check")


def run(m,data,code,start,end,**opts):
    t,b = e.run(m,data,code,start,end,book_type=U04Capped,**opts)
    require(t["peak_gross"]<=6.000001,"Gross limit")
    return dict(t,code=code.replace("U04-","U04x6-")),b


def main():
    codes = tuple("U04-"+label for label in PROFILES)
    paired.sim.init()
    rows,_ = paired.continuous(codes,run=run)
    save("u04-capped-history",rows)
    m,quotes,days = q.source()
    candles,clock = q.build(m,quotes,days,range(len(days)),days,q.TICK_START)
    dataset = e.prepare(q.engine(candles,q.FINAL))
    labels = {int(t):stamp(t) for t in dataset[0]["time"]}
    out = []
    for sample,schedule in [(0,None)]+[(i,q.prior.Schedule(pairs,labels))
            for i,pairs in q.prior.schedules(dataset[0]["time"])]:
        for c in codes:
            r,_ = run(*dataset,c,q.TICK_START,q.FINAL,clock=clock,pre=150,wire=250,extra=0,
                      cost=1,schedule=schedule)
            out.append(dict(sample=sample,**r))
    require(len(out)==65*len(codes),"Quote schedules")
    save("u04-capped-quotes",out)
    details = []
    for p in PROFILES:
        hist = {r["phase"]:r for r in rows if r["profile"]==p}
        main,*timing = [r for r in out if r["profile"]==p]
        net = [r["net"] for r in timing]
        require(main["sample"]==0 and all(r["sample"] for r in timing),"Timing")
        t = dict(profile=p,base=hist["base"]["net"],dd=hist["base"]["dd_pct"],
                 older=hist["older"]["net"],stress=hist["stress"]["net"],
                 main=main["net"],profitable=sum(x>0 for x in net),median=round(median(net),6))
        print(t,flush=True)
        details.append(t)
    save("u04-capped-summary",details)


if __name__=="__main__":
    main()
