"""Exploratory gross-at-order caps for P40. Archive-only, separate from the planned study."""
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_exposure4_gaps as stress
import m1_exposure4_quotes as quotes
import m1_frontier_gap as gap
from m1_exposure4 import Book,DOC,prepare,read,require,scale,f
from m1_exposure4_study import historical,past,sim
from m1_lab import EXT_START,EXT_END,FINAL,JULY,TICK_START,engine
from m1_sizing import MAX_LOT,replay

OUT = DOC/"limited"
MODELS = ("B02-P40","U04-P40")
LIMITS = (None,10,20)


class Limited(Book):
    """Use pre-order ask and the smaller of balance and equity. Never resize in transit."""
    def __init__(self,code,*args,limit,**opts):
        require(code in MODELS and limit in LIMITS,"Unplanned model or cap")
        super().__init__(code,*args,gross_limit=limit,**opts)
        require(self.limit==limit and self.variant in (0,4),"Unexpected inherited limit")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        raw = f.old.RobustBook.budget(self,minute)
        tier = raw*scale(self.profile,raw)
        ctx = self.info[minute]
        if self.variant==4 and ctx.kind=="pullback" and ctx.atr+f.EPS<8*spread:
            tier *= .5
        if self.limit:
            if basis<=0:
                return 0.
            unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
            free = max(0.,self.limit*basis/ask-sum(x.lots for x in positions))
            tier = min(tier,100*free*unit/basis)
        return tier

    def annotate(self,minute,p,prior):
        super().annotate(minute,p,prior)
        # Reconstruct submitted lots independently, with the cap in quantity space.
        ask = p.entry-p.side*self.slip+(p.entry_spread if p.side==-1 else 0.)
        risk = p.original_tier
        ctx = self.info[minute]
        if self.variant==4 and ctx.kind=="pullback" and ctx.atr+f.EPS<8*p.entry_spread:
            risk /= 2
        unit = abs(p.entry-p.original_sl)+self.slip+self.fee
        lots = p.basis*risk/100/unit
        if self.limit:
            lots = min(lots,self.limit*p.basis/ask-sum(t.lots for t in prior))
        require(p.lots==min(MAX_LOT,math.floor(100*lots+1e-10)/100),"Incorrect size at order")


class Watched(gap.Observe,Limited):
    pass


def self_test():
    from test_m1_frontier import OPEN,CASES,step,clock,plan,bar
    for code in MODELS:
        for limit in (10,20):
            def new(kind="original",atr=2.,**opts):
                info = {OPEN:f.Features("trend",1.,kind,atr,1)}
                return Limited(code,info,CASES[code[:3]],f.pace.S06,set(),{OPEN},
                               lambda _:atr,limit=limit,**opts)
            for side in (-1,1):
                tape = clock((0,3999.8),(151,4000.),(400,4000.6),(401,4001.))
                b = new(pre=150,wire=250,clock=tape)
                step(b,signal=plan(3999.8,side))
                p, = b.active
                q, = b.requests
                require(p.lots==q["lots"]==limit/4 and abs(p.gross-limit)<1.e-7 and
                        p.original_tier==4. and abs(p.entry-q["quote"]-.8-side*.1)<1.e-7,
                        "Cap or quote arrival mismatch")
                reduced = b.sizing(OPEN,side,4000.,4000.,.2,4000.-side,1000.,[p])
                require(reduced==0.,"Prior lots not reserved")
            for atr in (1.59,1.60):
                for streak,raw in enumerate((4.,1.5,1.)):
                    b = new("pullback",atr)
                    b.streak = streak
                    bar(b)
                    p, = b.active
                    factor = .5 if code[:3]=="U04" and atr<1.6 else 1.
                    require(p.tier==raw*factor,"Unexpected U04 adjustment or loss tier")


def run(dataset,code,limit,phase,start,end,*,clock=None,spread=.22,**opts):
    m,data = dataset
    args,plans,meta = data[code[:3]]
    cls = Watched if phase=="base" else Limited
    b = cls(code,meta,*args,limit=limit,clock=clock,**opts)
    r = replay(b,m,plans,start,end,spread=spread,ticks=clock.tape if clock else None)
    tr = b.ledger
    require(b.initial==1000 and b.leverage==500 and not b.active and
            abs(sum(t["usd"] for t in tr)-r["net_usd"])<1.e-5,"Ledger mismatch")
    require(all(t["portfolio_pct"]<=4.000001 and t["projected_day_pct"]>=-4.000001 and
                (not limit or t["gross_at_order"]<=limit+1.e-7) for t in tr),"Risk checks")
    if clock:
        quotes.measure(b,opts,dict(code=code,scenario=phase,sample=""),[])
    tag = dict(code=code,cap=limit or "none")
    def peak(k):
        return round(max(t[k] for t in tr),8)
    row = dict(**tag,phase=phase,sessions=r["days"],trades=len(tr),buys=r["buy"]["n"],
               sells=r["sell"]["n"],balance=r["balance"],net=r["net_usd"],
               dd_pct=r["equity_drawdown_pct"],peak_gross=peak("gross_at_order"),
               peak_book=peak("portfolio_pct"),peak_fill=peak("actual_open_pct"),
               peak_risk=r["max_stop_budget_pct"],peak_open=b.peak_open,
               cost_usd=round(sum(t["friction"] for t in tr),6))
    shock = None
    if phase=="base":
        gap.verify(tr,b.snapshots,b.exit_index)
        shock = dict(cap=tag["cap"],**stress.summarize(code,200,b.snapshots.values(),len(tr))[0])
    return row,shock


def scenarios():
    yield "older",historical(),past.START,past.END,{}
    full = prepare(engine(gap.load_extension()[0],EXT_END))
    yield "base",full,EXT_START,EXT_END,{}
    yield "late",full,JULY,EXT_END,{}
    yield "stress",full,EXT_START,EXT_END,sim.COSTS["stress"]
    del full
    m,tape,days = quotes.source()
    bars,clock = quotes.build(m,tape,days,range(len(days)),days,TICK_START)
    sample = prepare(engine(bars,FINAL))
    for name in ("fast","main","slow"):
        yield name,sample,TICK_START,FINAL,dict(clock=clock,**quotes.prior.settings(name))


def check(row,ref):
    for k,x in row.items():
        if k not in ("code","phase","cap"):
            require(abs(x-float(ref[k]))<1.e-6,f"Uncapped mismatch {k} {x} {ref[k]}")


def main():
    self_test()
    print("Order checks passed",flush=True)
    refs = {(r["code"],r["phase"]):r for r in read("history")}
    refs.update({(r["code"],r["scenario"]):r for r in read("quotes/fixed")
                 if r["scenario"] in ("fast","main","slow")})
    jumps = {r["code"]:r for r in read("gaps/summary") if float(r["jump_pct"])==2.}
    rows,gaps = [],[]
    for phase,series,a,z,opts in scenarios():
        for code in MODELS:
            for limit in LIMITS:
                row,shock = run(series,code,limit,phase,a,z,**opts)
                if limit is None:
                    check(row,refs[code,phase])
                    if shock:
                        check(shock,jumps[code])
                rows.append(row)
                if shock:
                    gaps.append(shock)
                print(phase,code,limit,row["net"],row["dd_pct"],shock and shock["max_loss_pct"],flush=True)
    require(len(rows)==42 and len(gaps)==6,"Missing results")
    f.pace.save("results",rows,OUT)
    f.pace.save("gaps",gaps,OUT)


if __name__=="__main__":
    main()
