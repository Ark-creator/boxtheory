"""Offline directional strategy variants for XAUUSD-STDc. No terminal APIs."""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_pace as pace
from m1_dispatch_rules import DispatchBook
from m1_scenarios import account
from m1_climate_signals import features
from m1_lab import DAY, require, ROOT
from m1_sizing import MIN_LOT

DOC = ROOT/"docs/research/m1-climate-mt5-2026-12-27"
CODES = ("S06","P12","V1","V2","V3","V4","V5","V6","V7","P12E3")
FOCUS = ("S06","P12","V6","V7")
ROUTED = ("V2","V6","V7")
FILTER = ("V5","V6","V7")
EPS = 1e-8


def save(name,rows):
    pace.save(name,rows,DOC)


def prepare(study):
    s = pace.s
    c,base,hot,strong,atr = s.features(study,{"L21":s.old.inputs(study)[0]["L21"]})["L21"]
    gated,adaptive,info,flags = features(study,base)
    data = {}
    for code in CODES:
        seq = adaptive if code in ROUTED else gated if code=="V1" else base
        args = (c,pace.S06,hot,flags if code in ROUTED else strong,atr)
        data[code] = (args,seq,info)
    return study.f.m,data


def fraction(ctx):
    if ctx.regime=="extreme" or ctx.ratio+EPS>=1.5:
        return .50
    return .75 if ctx.ratio+EPS>=1.25 else 1.


def screen(atr,close,bid,ask):
    if ask-bid>min(.40,.18*atr)+EPS:
        return "expensive"
    if abs(bid-close)>.15*atr+EPS:
        return "unstable"


class ClimateBook(pace.PaceBook,DispatchBook):
    def __init__(self,key,info,*args,**kwargs):
        policy = "E3" if key in (*FILTER,"P12E3") else "E0"
        super().__init__("P12" if key in ("P12","V7","P12E3") else "S06",*args,policy=policy,**kwargs)
        self.key,self.info = key,info
        self.partial = key in ("V4","V6","V7")
        self.cuts = {}

    def budget(self,minute):
        pct = super().budget(minute)
        return pct*fraction(self.info[minute]) if self.key in ("V3","V6","V7") else pct

    def entry_guard(self,minute,plan,bid,ask):
        prior = super().entry_guard(minute,plan,bid,ask)
        if prior or self.key not in FILTER:
            return prior
        return screen(plan.atr,self.signal_close,bid,ask)

    def manage(self,minute,bid,ask):
        # ManagedBook has already settled protective stops, targets and expiry.
        # The first quote may be visited twice when a new order is being checked.
        if not self.partial or self.managed_at==minute:
            return
        self.managed_at = minute
        for p in self.active:
            mark = bid if p.side>0 else ask
            gain = p.side*(mark-p.entry)
            if minute<=p.opened or p.partial_lots or gain+EPS<1.5*p.risk:
                continue
            cut = (round(p.original_lots*100)//2)/100
            if cut<MIN_LOT or p.lots-cut<MIN_LOT-EPS:
                continue
            p.partial_lots = cut
            p.partial_usd = cut*(gain-self.slip-self.fee)
            self.realize(p.partial_usd)
            p.lots = round(p.lots-cut,2)
            self.cuts[p.opened] = (minute,mark-p.side*self.slip,ask-bid)
            self.partials += 1
            self.last_exit = minute

    def finish(self,minute,event):
        p = event[-1]
        super().finish(minute,event)
        t = self.ledger[-1]
        ctx = self.info[p.opened]
        when,price,spread = self.cuts.get(p.opened,(None,None,None))
        if when is not None:
            require(p.opened<when<=minute and p.lots>=MIN_LOT and
                    abs(t["partial_usd"]-p.partial_lots*(p.side*(price-p.entry)-self.fee))<EPS,
                    "Partial settlement mismatch")
            t["friction"] += p.partial_lots*((p.entry_spread if p.side==1 else spread)+2*self.slip+self.fee)
        t.update(regime=ctx.regime,ratio=ctx.ratio,
                 kind=ctx.kind if self.key in ROUTED else "original",
                 cut_at=when,cut_price=price,remaining=p.lots)


def run(m,data,code,start,end,*,clock=None,spread=.22,**opts):
    args,plan,info = data[code]
    b = ClimateBook(code,info,*args,clock=clock,**opts)
    r = pace.s.replay(b,m,plan,start,end,spread=spread,ticks=clock.tape if clock else None)
    days = np.unique(m["time"][m["time"].searchsorted(start):m["time"].searchsorted(end)]//DAY)
    tr = b.ledger
    curve,peak,hit = account(tr,days)
    require(not b.active and b.leverage==500 and b.initial==1000 and b.peak_open<=10 and
            len(set(t["opened"] for t in tr))==len(tr) and
            max(Counter(t["opened"]//DAY for t in tr).values(),default=0)<=10 and
            abs(r["balance"]-curve[-1])<1e-5 and b.closed_peak+EPS>=peak and
            sum(t["partial_lots"]>0 for t in tr)==b.partials==len(b.cuts),"Account audit")
    require(all(t["opened"]//DAY==t["closed"]//DAY and t["closed"]-t["opened"]<=3600 and
                t["context"]!="opposite" and t["portfolio_pct"]<=3+EPS and
                t["projected_day_pct"]>=-3-EPS and t["tier"]<=2 and
                0<t["planned"]<=t["tier"]*t["basis"]/100+EPS and
                abs(t["lots"]-t["partial_lots"]-t["remaining"])<EPS and
                abs(t["usd"]-t["partial_usd"]-t["remaining"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<1e-6
                for t in tr),"Risk or volume reconciliation")
    filtered = sum(b.skips[k] for k in ("expensive","unstable"))
    if clock:
        filtered += sum(t["gate"] in ("expensive","unstable") for t in b.trace)
        require(sum(q["status"]=="filled" for q in b.requests)==len(tr) and
                not any(q["status"]=="submitted" for q in b.requests),"Incomplete order ledger")
    return dict(code=code,sessions=r["days"],trades=len(tr),buys=r["buy"]["n"],sells=r["sell"]["n"],
                balance=r["balance"],net=r["net_usd"],dd_pct=r["equity_drawdown_pct"],
                peak_closed=round(b.closed_peak,6),peak_flat=round(peak,6),partials=b.partials,
                filtered=filtered,first_hit_day=hit,peak_risk=r["max_stop_budget_pct"],
                worst_trade_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
                peak_open=b.peak_open,reduced=sum(code in ("V3","V6","V7") and
                fraction(info[t["opened"]])<1 for t in tr),refresh_rejects=sum(
                t["gate"]=="outside_tolerance" for t in b.trace)),b
