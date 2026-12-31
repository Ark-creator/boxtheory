"""Single post-study test of gradual reduction as equity falls. No selection."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)
from m1_j18turn import EPS,read,save,require,run,enrich,prepare
from m1_j18turn_components import SplitBook,periods,source,build,TICK_START,FINAL,engine,settings
from m1_j18turn_quotes import Schedule,schedules,stamp
from m1_j18turn_markets import sim,paths,draw,market,END,FIRST,SECOND,REGIMES,long_init

CODE = "T48-P35"


def reduce_cap(ceiling,basis,peak):
    w = max(0.,min(1.,(basis/peak-.96)/.02))
    return 2.+(ceiling-2.)*w


class Gradual(SplitBook):
    def __init__(self,*args,signals="break+spike",**kw):
        super().__init__(*args,guards="both",signals=signals,**kw)

    def decision(self,minute,side,cost,basis,peak):
        cap,label = super().decision(minute,side,cost,basis,peak)
        value = reduce_cap(cap,basis,peak)
        require(2.-EPS<=value<=cap+EPS,"Higher exposure at fixed state")
        return value,label


class Watched(paths.Monitored,Gradual):
    pass


def path(job):
    rep,k = job
    src = sim.SOURCE
    long = rep>=SECOND
    plan = draw(src,rep) if long else src.draw(rep)
    m,_ = market(src,plan,rep,k)
    data = prepare(engine(src.frames(m),END))
    fingerprint = sim.fingerprint(m)
    out = []
    for cost in sim.COSTS:
        t,_,tr = paths.replay(data,"P35",cost,runner=run,model="T48",book_type=Watched)
        require(not t["stopout"] and t["gross_max"]<=4.800001,"Path risk")
        out.append(dict(design="long" if long else "short",draw=rep,regime=REGIMES[k],
                        sha256=fingerprint,**t))
    return out


def paths_test():
    manifest = {(t["draw"],t["regime"]):t["sha256"]for t in read("prices")}
    targets = {(t["draw"],t["regime"],t["cost"]):t for t in read("results") if t["code"]==CODE}
    out = []
    for first,n,init in ((FIRST,32,sim.init),(SECOND,16,long_init)):
        jobs = [(r,k)for r in range(first,first+n)for k in range(12)]
        with ProcessPoolExecutor(6,initializer=init) as pool:
            for g in pool.map(path,jobs):
                for r in g:
                    key = str(r["draw"]),r["regime"]
                    require(r["sha256"]==manifest[key],"Path changed")
                    out.append(compare(r,targets.pop((*key,r["cost"]))))
                if len(out)%384==0:
                    print("Gradual",len(out),"path replays",flush=True)
    require(not targets and len(out)==1152,"Path coverage")
    save("gradual-paths",out)


def compare(r,ref):
    net,dd = float(ref["net"]),float(ref["dd_pct"])
    return dict(**r,original_net=net,original_dd=dd,net_change=round(r["net"]-net,6),
                drawdown_change=round(r["dd_pct"]-dd,6))


def account(data,a,z,ref,**opts):
    r,b = run(*data,CODE,a,z,book_type=Gradual,**opts)
    require(abs(sum(x["usd"] for x in b.ledger)-r["net"])<1e-5 and r["peak_gross"]<=4.800001,"Reconciliation")
    return compare({k:r[k]for k in ("sessions","trades","net","dd_pct","peak_gross","above_four")},ref)


def candles(phase):
    sim.init()
    _,raw,a,z = next(p for p in periods()if p[0]==phase)
    data = enrich(raw)
    rows = []
    for t in read("spread"):
        if t["code"]!=CODE or t["phase"]!=phase:
            continue
        cost = t["cost"]
        opts = dict(sim.COSTS[cost],spread=float(t["spread"]))
        info = account(data,a,z,t,**opts)
        alt,_ = run(*data,CODE,a,z,book_type=Gradual,signals="break",**opts)
        rows.append(dict(phase=phase,cost=cost,spread=t["spread"],**info,break_only_net=alt["net"],
                         spike_effect=round(info["net"]-alt["net"],6),original_spike_effect=t["spike_effect"]))
    return rows


def quotes():
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    data = prepare(engine(bars,FINAL))
    refs = {(t["scenario"],t["sample"]):t for t in read("quotes/fixed")+read("quotes/delay")if t["code"]==CODE}
    minutes = data[0]["time"]
    labels = {int(t):stamp(t)for t in minutes}
    rows = []
    for i,delays in [("",None),*schedules(minutes)]:
        for cost,mode in (("base","main"),("stress","stress")):
            opts = dict(settings(mode),clock=clock)
            tag = mode
            if i:
                opts.update(schedule=Schedule(delays,labels))
                tag = "jitter" if mode=="main" else "jitter_stress"
            r = account(data,TICK_START,FINAL,refs.pop((tag,str(i))),**opts)
            rows.append(dict(scenario=tag,sample=i,cost=cost,**r))
    require(not refs and len(rows)==130,"Quote coverage")
    return rows


if __name__=="__main__":
    require(reduce_cap(4.8,960,1000)==2. and reduce_cap(4.8,980,1000)==4.8 and
            abs(reduce_cap(4.8,970,1000)-3.4)<1e-9 and reduce_cap(2.,970,1000)==2.,"Slope")
    if "--paths" in sys.argv:
        paths_test()
    else:
        table = [r for phase in ("base","late") for r in candles(phase)]
        require(len(table)==20,"Candle coverage")
        save("gradual-spread",table)
        save("gradual-quotes",quotes())
        print("20 candle pairs and 130 quote replays")
