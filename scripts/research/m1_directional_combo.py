"""One exploratory combination using two previously tested policies. Archived data only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_directional as m
import m1_directional_history as h
import m1_directional_quotes as q
import m1_directional_gaps as gap
from m1_directional import require,save,read,stamp,DAY

CODE = "BuyRisk-P35"
MODELS = ("E03Q","Bear","BuyRisk")
LABEL = "BearRisk"
KEY = LABEL+"-P35"


def combine(pair):
    bars,data = pair
    return bars,dict(data,BuyRisk=data["Bear"])


def tag(r):
    require(r["code"]==CODE,"Unexpected sizing")
    return dict(r,model=LABEL,code=KEY)


def history():
    h.sim.init()
    out,spread,trades,windows = [],[],[],[]
    early = {}
    ref = {(t["model"],t["phase"],t["cost"]):t for t in read("history")}
    for phase,data,a,z in h.periods():
        combo = combine(data)
        for cost,opts in h.sim.COSTS.items():
            for name in MODELS:
                r,_ = m.run(*data,name+"-P35",a,z,**opts)
                require(all(abs(r[k]-float(ref[name,phase,cost][k]))<1.e-6 for k in h.CHECKS),
                        "Historical reference failed")
            r,b = m.run(*combo,CODE,a,z,**opts)
            require(all(t["side_scale"]==(.5 if t["side"]>0 else 1.)
                        and (t["side"]==1 or (float(t["body"])<0 and t["m5"]==-1
                             and -1 in (t["m15"],t["m30"]))) for t in b.ledger),"Order mix")
            out.append(dict(phase=phase,cost=cost,**tag(r)))
            trades.extend(h.fills(KEY,b,cost,phase))
            if phase=="early":
                early[cost] = b.ledger
            if phase=="base":
                require(early[cost]==[t for t in b.ledger if t["opened"]<h.JULY],"Prefix changed")
                if cost=="base":
                    stress(combo,r,b)
            if phase in ("base","late"):
                for shift in range(-2,3):
                    width = round(opts["spread"]+shift/100,2)
                    x,_ = m.run(*combo,CODE,a,z,**dict(opts,spread=width))
                    if not shift:
                        require(x==r,"Spread center mismatch")
                    spread.append(dict(phase=phase,cost=cost,change_cents=shift,spread=width,**tag(x)))
    save("combo/history",out)
    save("combo/trades",trades)
    save("combo/spread",spread)
    print("Verified historical comparisons",flush=True)
    days = sorted({int(t)//DAY*DAY for t in combo[0]["time"] if h.JULY<=t<h.EXT_END})
    for i,(left,right) in enumerate(zip(days,days[41:])):
        for cost,opts in h.sim.COSTS.items():
            r,b = m.run(*combo,CODE,left,right+DAY,**opts)
            first = round(sum(t["usd"] for t in b.ledger if t["closed"]<days[i+21]),6)
            require(r["sessions"]==42,"Window size")
            windows.append(dict(start=stamp(left)[:10],last=stamp(right)[:10],cost=cost,disjoint=i%42==0,
                                first_net=first,second_net=round(r["net"]-first,6),**tag(r)))
    require(len(windows)==168,"Window count")
    save("combo/windows",windows)
    print("Exploratory windows complete",flush=True)


def stress(data,ref,book):
    class Observed(gap.gap.Observe,m.Book):
        pass
    x,b = m.run(*data,CODE,h.EXT_START,h.EXT_END,book_type=Observed,**h.sim.COSTS["base"])
    require(x==ref and b.moves==book.moves and b.ledger==book.ledger,"Gap trade mismatch")
    gap.gap.verify(b.ledger,b.snapshots,b.exit_index)
    audit = gap.orders(b,data[0],data[1]["Bear"]["U04"][1])
    views = b.snapshots.values()
    rows = []
    for bp in gap.gap.BPS:
        row,_,_ = gap.summarize(KEY,bp,views,len(b.ledger))
        for label,s in (("buy",1),("sell",-1)):
            row[label+"_max_loss_pct"] = round(max(gap.gap.shock(at,bp)["lost_pct"]
                                                   for at in views if at.side==s),6)
        rows.append(dict(**row,**audit))
    save("combo/gaps",rows)


def quotes():
    raw = q.source()
    bars,clock = q.build(*raw,range(15),raw[2],q.TICK_START)
    data = m.prepare(q.engine(bars,q.FINAL))
    combo = combine(data)
    ref = {(r["scenario"],r["sample"],r["model"]):r for t in ("fixed","delay")
           for r in read("quotes/"+t) if r["model"] in MODELS}
    rows,risk,events = [],[],[]
    def play(mode,sample,opts):
        for n in MODELS:
            r,_ = q.trial(data,clock,n+"-P35",mode,sample,opts,risk,events)
            t = ref.pop((mode,str(sample),n))
            require(all(float(t[k])==r[k] for k in h.CHECKS),"Quote control")
        r,_ = q.trial(combo,clock,CODE,mode,sample,opts,risk,events)
        rows.append(tag(r))
    for mode in q.FIXED:
        play(mode,"",q.settings(mode))
    minutes = data[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for draw,delays in q.schedules(minutes):
        timing = q.Schedule(delays,labels)
        for mode,setting in (("jitter","main"),("jitter_stress","stress")):
            play(mode,draw,dict(**q.settings(setting),schedule=timing))
    require(not ref and len(rows)==130 and not events,"Incomplete comparison or overrun")
    save("combo/quotes",rows)
    print("Verified 390 controls and 130 quote trials",flush=True)


if __name__=="__main__":
    sys.addaudithook(q.q.offline)
    (m.DOC/"combo").mkdir(exist_ok=True)
    for task in sys.argv[1:] or ("history","quotes"):
        {"history":history,"quotes":quotes}[task]()
