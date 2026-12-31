"""Offline paired refinements of B02 and B18 on archived MT5 data."""
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_robust as old
from m1_robust import DAY, EPS, account, fraction, pace, prior, require
from m1_climate_signals import Context
from replay_m1_swing import prices

DOC = pace.ROOT/"docs/research/m1-frontier-mt5-2026-12-27"
CONTROLS = ("S06","P12","W6","B02","B18")
NAMES = {1:"6x gross exposure limit",2:"10x gross exposure limit",
         3:"Risk reduction at 3% and 6% drawdown",4:"Half size on low ATR pullbacks",
         5:"Pause after two daily losses",6:"Half size against M30",
         7:"Ten-minute pause after a loss",8:"5R ceiling on strong signals",
         9:"5R ceiling",10:"M30 confirmation on pullbacks",11:"Two tickets maximum",
         12:"Half size on high-cost trades",13:"10x limit, drawdown sizing and 5R",
         14:"6x limit, low ATR sizing and strong 5R"}
CODES = (*CONTROLS,*(f"{prefix}{i:02d}" for prefix in "UT" for i in NAMES))


def save(name,rows):
    pace.save(name,rows,DOC)


def parent(code):
    require(code in CODES,"Unknown strategy")
    return code if code in CONTROLS else "B02" if code.startswith("U") else "B18"


def number(code):
    return 0 if code in CONTROLS else int(code[1:])


def focus():
    picks = [r["code"] for r in pace.read("selection",DOC) if r["selected"]=="True"]
    require(len(picks)==1 and picks[0] in CODES[5:],"Run selection first")
    return (*CONTROLS,picks[0])


@dataclass(frozen=True)
class Features(Context):
    m30: int


def prepare(study):
    m,base = old.prepare(study)
    _,all_plans,meta = base["B02"]
    info = {}
    for i in all_plans:
        t = int(m["time"][i])
        info[t] = Features(**vars(meta[t]),m30=int(study.model.body[30][study.idx[i]]))
    confirmed = {i:p for i,p in all_plans.items() if p.period!=21 or
                 info[int(m["time"][i])].m30==p.side}
    data = {}
    for code in CODES:
        args,plans,_ = base[parent(code)]
        n = number(code)
        case = args[0]
        if n in (9,13):
            case = replace(case,cap=5)
        if n==11:
            case = replace(case,capacity=2)
        data[code] = ((case,*args[1:]),confirmed if n==10 else plans,info)
    return m,data


class FrontierBook(old.RobustBook):
    def __init__(self,code,info,*args,gross_limit=None,**opts):
        super().__init__(parent(code),info,*args,**opts)
        self.variant = number(code)
        self.limit = 6 if self.variant in (1,14) else 10 if self.variant in (2,13) else None
        if gross_limit is not None:
            require(self.variant in (0,4) and gross_limit>0,"Unexpected extra exposure limit")
            self.limit = gross_limit
        self.previous_loss = None
        self.adjusted = None

    def step(self,minute,bid,ask,plan,*args,**kwargs):
        if plan and self.variant in (8,14):
            self.case = replace(self.case,cap=5 if minute in self.strong else 4)
        return super().step(minute,bid,ask,plan,*args,**kwargs)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        tier = super().budget(minute)
        n,ctx = self.variant,self.info[minute]
        if n in (3,13):
            dd = 100*(1-self.balance/self.closed_peak)
            tier *= .5 if dd+EPS>=6 else .75 if dd+EPS>=3 else 1.
        if ((n in (4,14) and ctx.kind=="pullback" and ctx.atr+EPS<8*spread)
                or (n==6 and ctx.m30==-side)
                or (n==12 and spread+.27>abs(quote-stop)*.25+EPS)):
            tier *= .5
        if self.limit:
            if basis<=0:
                return 0.
            free = max(0.,self.limit*basis/ask-sum(p.lots for p in positions))
            unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
            tier = min(tier,100*free*unit/basis)
        return tier

    def budget(self,minute):
        return super().budget(minute) if self.adjusted is None else self.adjusted

    def entry_guard(self,minute,plan,bid,ask):
        if self.variant==5 and self.losses>=2:
            return "two_losses"
        if self.variant==7 and self.previous_loss is not None and minute-self.previous_loss<600:
            return "cooldown"
        self.adjusted = None
        if self.limit or self.variant in (3,4,6,12):
            bracket = prices(plan,self.signal_close,bid,ask,self.rules.reward)
            if not isinstance(bracket,str):
                quote,stop,_ = bracket
                basis = min(self.balance,self.equity(bid,ask))
                self.adjusted = self.sizing(minute,plan.side,quote,ask,ask-bid,stop,basis,self.active)
        return super().entry_guard(minute,plan,bid,ask)

    def annotate(self,minute,p,prior):
        # In delayed execution the guard ran on the shadow account. Reconstruct
        # its decision using only the submitted prices, before the order arrives.
        quote = p.entry-p.side*self.slip
        ask = quote if p.side==1 else quote+p.entry_spread
        self.adjusted = self.sizing(minute,p.side,quote,ask,p.entry_spread,p.original_sl,p.basis,prior)
        p.original_tier = super().budget(minute)
        p.gross = ask*(p.lots+sum(x.lots for x in prior))/p.basis
        require(not self.limit or p.gross<=self.limit+EPS,"Notional limit exceeded")
        super().annotate(minute,p,prior)

    def finish(self,minute,event):
        super().finish(minute,event)
        t,p = self.ledger[-1],event[-1]
        t.update(original_tier=p.original_tier,gross_at_order=p.gross,m30=self.info[p.opened].m30)
        if t["usd"]<0:
            self.previous_loss = minute


def run(m,data,code,start,end,*,clock=None,spread=.22,omit=(),book_type=FrontierBook,**opts):
    args,plans,meta = data[code]
    if omit:
        plans = {i:p for i,p in plans.items() if int(m["time"][i])//DAY not in omit}
    b = book_type(code,meta,*args,clock=clock,**opts)
    r = pace.s.replay(b,m,plans,start,end,spread=spread,ticks=clock.tape if clock else None)
    lo,hi = np.searchsorted(m["time"],[start,end])
    tr = b.ledger
    curve,high,hit = account(tr,np.unique(m["time"][lo:hi]//DAY))
    require(b.initial==1000 and b.leverage==500 and not b.active and b.peak_open<=10 and
            len({t["opened"] for t in tr})==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            abs(curve[-1]-b.balance)<EPS and b.closed_peak+EPS>=high and
            sum(t["partial_lots"]>0 for t in tr)==b.partials==len(b.cuts) and
            (b.partial or not b.partials),"Account mismatch")
    require(all(t["opened"]//DAY==t["closed"]//DAY and t["closed"]-t["opened"]<=3600 and
                t["context"]!="opposite" and t["portfolio_pct"]<=3+EPS and
                t["projected_day_pct"]>=-3-EPS and 0<t["tier"]<=2 and
                0<t["planned"]<=t["tier"]*t["basis"]/100+EPS and
                (not b.bits&1 or t["regime"]!="extreme") and
                (b.bits&2 or t["kind"]=="original") and
                abs(t["lots"]-t["remaining"]-t["partial_lots"])<EPS and
                abs(t["usd"]-t["partial_usd"]-t["remaining"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<EPS
                for t in tr),"Position mismatch")
    gates = ("expensive","unstable")
    filtered = sum(b.skips[k] for k in gates)
    if clock:
        filtered += sum(t["gate"] in gates for t in b.trace)
        require(sum(q["status"]=="filled" for q in b.requests)==len(tr)
                and all(q["status"]!="submitted" for q in b.requests),"Unsettled orders")
    return dict(code=code,sessions=r["days"],trades=len(tr),buys=r["buy"]["n"],sells=r["sell"]["n"],
                balance=r["balance"],net=r["net_usd"],dd_pct=r["equity_drawdown_pct"],
                peak_closed=round(b.closed_peak,6),peak_flat=round(high,6),partials=b.partials,
                filtered=filtered,first_hit_day=hit,peak_risk=r["max_stop_budget_pct"],
                worst_trade_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
                peak_open=b.peak_open,reduced=sum(bool(b.bits&4) and fraction(meta[t["opened"]])<1
                                                for t in tr),
                refresh_rejects=sum(t["gate"]=="outside_tolerance" for t in b.trace),
                resized=sum(t["tier"]+EPS<t["original_tier"] for t in tr),
                pullbacks=sum(t["kind"]=="pullback" for t in tr)),b
