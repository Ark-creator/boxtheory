"""Independent M1 long entries, short confirmation, trailing and risk policies. Offline only."""
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04select_guard as guard
import m1_levelentry as levels
import m1_climate_signals as climate
import m1_u04adaptive as adaptive
import m1_hybrid as hybrid
import m1_entryguard as entry
from m1_u04select_guard import DAY, EPS, ROOT, j, require, stamp, base

DOC = ROOT/"docs/research/m1-directional-mt5-2026-12-29"
BENCH = ("E03Q","EGuard")
NEW = ("BuyOnly","SellOnly","Reversal","Retest","Trend","BuyMix","AddBuys","Bear","EntryPair",
       "BuyEarly","BuyLate","SellEarly","SellLate","TrailPair","BuyRisk","SellRisk","RiskPair","Split")
LIMITS = dict.fromkeys((*BENCH,*NEW),4.)
TYPES = {31:"reversal",32:"retest",33:"trend",21:"pullback"}


def panel():
    return tuple(name+"-P35" for name in LIMITS)


def parent(name):
    require(name in LIMITS,"Unknown model")
    return name if name in BENCH else "E03Q"


def save(name,rows):
    j.f.pace.save(name,rows,DOC)


def read(name):
    return j.f.pace.read(name,DOC)


def trail(name,side):
    if name in ("TrailPair","Split"):
        name = "BuyEarly" if side==1 else "SellLate"
    tag = "Buy" if side==1 else "Sell"
    if name==tag+"Early":
        return 1.,1.25
    if name==tag+"Late":
        return 2.25,2.5
    return 1.75,2.


def scale(name,side):
    if side==1 and name in ("BuyRisk","RiskPair","Split"):
        return .5
    if side==-1 and name in ("SellRisk","RiskPair","Split"):
        return .75
    return 1.


def buy_proposals(study,regime):
    f,body = study.f,study.model.body
    m,i,a = f.m,f.i,f.atr
    times = m["time"][i]
    hour = times%DAY//3600
    active = ((hour>=9)&(hour<12))|((hour>=15)&(hour<19))
    ordinary = active & (regime!="extreme") & (f.trend!=-1) & (f.c-f.o+EPS>=.25*a)
    ordinary &= ((f.hi-f.c)*3<=f.hi-f.lo+EPS) & (a>0) & np.isfinite(a)
    support = f.bounds(m,i-2,30)[0]
    resistance = f.bounds(m,i-4,30)[1]
    high = f.bounds(m,i-1,10)[1]
    # end indices are exclusive. i-1 is the last fully closed candle.
    bounce = (f.pl<=support-.10*a+EPS)&(f.pc>support)&(f.c>f.ph)
    before = np.minimum.reduce([m["close"][i-k] for k in (3,4,5)])
    retest = ((before<=resistance)&(f.pc>resistance)&(abs(f.lo-resistance)<=.30*a+EPS)
              &(f.c>resistance)&((body[5]==1)|(body[15]==1)))
    trend = ((f.trend==1)&(body[5]==1)&(body[15]==1)&(f.c>high)&(f.c-f.o+EPS>=.50*a))
    out = {}
    for period,flag,edge in ((31,bounce,support),(32,retest,resistance),(33,trend,high)):
        candidates = f.build(np.where(ordinary & flag,1,0),edge,period=period)
        selected = {}
        last = -10**12
        for k,p in candidates.items():
            now = int(m["time"][k])
            if now-last>=300:
                selected[k] = p
                last = now
        out[TYPES[period]] = selected
    return out


def context(study,k,p,regime,ratios,ranges):
    f,body = study.f,study.model.body
    x = study.idx[k]
    ctx = adaptive.Context(regime=str(regime[x]),ratio=float(ratios[x]),kind=TYPES[p.period],
            atr=float(f.atr[x]),m5=int(body[5][x]),m15=int(body[15][x]),m30=int(body[30][x]))
    ctx = entry.features(f.m,k,j.features(f.m,k,hybrid.features(f.m,k,ctx)))
    return levels.Context(**vars(ctx),levels=levels.features(f.m,k,p,ctx,ranges))


def prepare(study):
    m,original = guard.prepare(study)
    args,plans,meta = original["U04"]
    regime,ratios = climate._classify(study.f)
    extras = buy_proposals(study,regime)
    old_buys = {k:p for k,p in plans.items() if p.side==1}
    sells = {k:p for k,p in plans.items() if p.side==-1}
    def bear(k):
        c = meta[int(m["time"][k])]
        return c.body<0 and c.m5==-1 and -1 in (c.m15,c.m30)
    filtered = {k:p for k,p in sells.items() if bear(k)}
    # Never displace a sell signal with a competing buy in the same minute.
    for values in extras.values():
        for k in sells.keys() & values.keys():
            del values[k]
    mix = extras["trend"] | extras["retest"] | extras["reversal"]
    ranges,info = {},{}
    strong = set()
    for k,p in mix.items():
        when = int(m["time"][k])
        c = context(study,k,p,regime,ratios,ranges)
        info[when] = c
        if (study.f.trend[study.idx[k]]==1 and c.m5==c.m15==c.m30==1
                and c.body+1.e-9>=.5*c.atr):
            strong.add(when)
    def build(short,long,keep=False):
        both = short | long
        old = {k:p for k,p in both.items() if p.period not in (31,32,33)}
        times = {int(m["time"][k]) for k in old}
        flagged = (args[3]&times) | (strong-times)
        # Keep setup metadata consistent when several types triggered together.
        local = {}
        for k,p in both.items():
            t = int(m["time"][k])
            c = meta[t] if k in old else info[t]
            if k not in old and c.kind!=TYPES[p.period]:
                c = replace(c,kind=TYPES[p.period])
            local[t]=c
        return {"U04":((*args[:3],flagged,args[4]),both,local)}
    data = dict.fromkeys(LIMITS,original)
    data["BuyOnly"] = build({},old_buys)
    data["SellOnly"] = build(sells,{})
    for key in ("Reversal","Retest","Trend"):
        data[key] = build(sells,extras[key.lower()])
    data["BuyMix"] = build(sells,mix)
    data["AddBuys"] = build(sells,mix|old_buys)
    data["Bear"] = build(filtered,old_buys)
    data["EntryPair"] = data["Split"] = build(filtered,mix)
    return m,data


def inputs(data,name):
    return data[name]


class Book(guard.Book):
    @staticmethod
    def parse(code):
        require(code in panel() or code=="U04-P35","Unexpected profile")
        return j.Book.parse("U04-P35")

    def __init__(self,code,*args,**opts):
        name = code.split("-")[0]
        super().__init__(parent(name)+"-P35",*args,**opts)
        self.test_name = name
        require((self.policy_rule.trigger,self.policy_rule.distance)==(1.75,2.),"Reference trailing")

    def entry_guard(self,minute,plan,bid,ask):
        if self.test_name in BENCH:
            return super().entry_guard(minute,plan,bid,ask)
        return base.Book.entry_guard(self,minute,plan,bid,ask)

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        if self.test_name in BENCH:
            return super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
        if basis<=0:
            return 0.
        ctx = self.info[minute]
        raw = j.f.old.RobustBook.budget(self,minute)
        tier = raw*j.base.scale(self.profile,raw)
        if ctx.kind=="pullback" and ctx.atr+j.f.EPS<8*spread:
            tier *= .5
        d = base.decide("E03Q",ctx,side,spread+2*self.slip+self.fee,basis,self.closed_peak)
        factor = scale(self.test_name,side)*d.factor
        free = max(0.,4.*factor*basis/ask-sum(p.lots for p in positions))
        unit = abs(quote+side*self.slip-stop)+self.slip+self.fee
        return min(tier*factor,100*free*unit/basis)

    def annotate(self,minute,p,prior):
        if self.test_name in BENCH:
            return super().annotate(minute,p,prior)
        base.Book.annotate(self,minute,p,prior)
        p.selected = False
        factor = self.tickets[minute].factor*scale(self.test_name,p.side)
        p.factor,p.ceiling = factor,4.*factor
        self.tickets[minute] = self.tickets[minute]._replace(factor=factor,ceiling=p.ceiling)
        require(p.gross<=p.ceiling+EPS and p.tier<=p.original_tier*factor+EPS,"Directional size exceeded")

    def manage(self,minute,bid,ask):
        if not self.active or self.test_name in BENCH:
            return super().manage(minute,bid,ask)
        side = self.active[0].side
        require(all(p.side==side for p in self.active),"Opposite positions")
        trigger,distance = trail(self.test_name,side)
        policy = self.policy_rule
        if (trigger,distance)==(policy.trigger,policy.distance):
            return super().manage(minute,bid,ask)
        self.policy_rule = replace(policy,trigger=trigger,distance=distance)
        try:
            return super().manage(minute,bid,ask)
        finally:
            self.policy_rule = policy

    def finish(self,minute,event):
        super().finish(minute,event)
        t = self.ledger[-1]
        trigger,distance = trail(self.test_name,t["side"])
        t.update(setup_type=TYPES.get(t["period"],"original"),trail_trigger=trigger,
                 trail_distance=distance,side_scale=scale(self.test_name,t["side"]))


def run(m,data,code,a,z,*,book_type=Book,**opts):
    require(code in panel(),"Unknown account")
    name = code.split("-")[0]
    r,b = base.original.old.run(m,inputs(data,name),code,a,z,book_type=book_type,**opts)
    tr = b.ledger
    require(b.name=="E03Q" and b.test_name==r["model"]==name and len(b.moves)==b.trail_updates
            and all(t["signal_side"]==t["side"] and t["session"]!="12-15" and
                    t["trail_eligible"]!=t["selected"] and t["gross_at_order"]<=4.*t["side_scale"]+EPS
                    for t in tr),"Account checks")
    r.update(parent=parent(name),selected=sum(t["selected"] for t in tr),
             buy_net=round(sum(t["usd"] for t in tr if t["side"]==1),6),
             sell_net=round(sum(t["usd"] for t in tr if t["side"]==-1),6),
             new_buys=sum(t["period"] in (31,32,33) for t in tr),
             buy_tightened=sum(t["side"]==1 and t["sl"]!=t["original_sl"] for t in tr),
             sell_tightened=sum(t["side"]==-1 and t["sl"]!=t["original_sl"] for t in tr))
    return r,b
