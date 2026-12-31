"""Post-study diagnostic. Require first-touch confirmation or omit the new entries."""
from pathlib import Path
from statistics import median
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_u04blend_quotes as q
if __name__=="__main__":
    sys.addaudithook(q.offline)
from m1_faswitch import (run,save,read,require,prepare,j,Context,EPS,PRIMARY,DAY,
    BREAKOUT,CandleContext,directional_features,np,_classify,stamp)
from m1_faswitch_history import sim,past,engine,EXT_START,JULY,EXT_END,early
from m1_j18turn_quotes import source,build,FINAL,TICK_START,settings,schedules,Schedule


def first_touch(m,i,side,level):
    for k in range(i,min(i+10,len(m)-1)):
        if m["time"][k+1]-m["time"][i]!=(k+1-i)*60:
            return
        point = m["low"][k] if side==1 else m["high"][k]
        if side*(point-level)<=0:
            c = m["close"][k]
            if side*(c-level)>0 and side*(c-m["open"][k])>0:
                return k+1
            return


def streams(study):
    m,data = prepare(study)
    args,base,base_meta = data["original"]
    f,idx,body = study.f,study.idx,study.model.body
    signs = np.zeros(len(f.i),int)
    levels = np.zeros(len(f.i),float)
    times = {}
    for i,p in data["U04"][1].items():
        if p.period!=BREAKOUT:
            continue
        k = first_touch(m,i,p.side,p.level)
        if k is None or k in base or k not in idx:
            continue
        x = idx[k]
        if f.trend[x]==body[5][x]==body[15][x]==p.side:
            signs[x],levels[x] = p.side,p.level
            times[k] = i
    retests = f.build(signs,levels,period=BREAKOUT)
    regime,ratio = _classify(f)
    info = dict(base_meta)
    added = set()
    for k,p in retests.items():
        x = idx[k]
        a = CandleContext(str(regime[x]),float(ratio[x]),"breakout",float(p.atr),
                          int(body[30][x]),int(body[5][x]),int(body[15][x]))
        ctx = j.features(m,k,directional_features(m,k,a))
        t = int(m["time"][k])
        require(0<t-int(m["time"][times[k]])<=600 and k not in base,"Invalid retest")
        info[t] = Context(**vars(ctx),body=float(f.c[x]-f.o[x]))
        added.add(t)
    args = (*args[:3],set(args[3])-added,args[4])
    new = (args,dict(sorted((base|retests).items())),info)
    return m,{"skip":{"U04":data["original"]},"retest":{"U04":new},"direct":data}


def trial(inputs,a,z,phase,cost,opts,ref,sample=""):
    m,datasets = inputs
    for model in PRIMARY:
        code = model+"-P35"
        for strategy,data in datasets.items():
            r,b = run(m,data,code,a,z,**opts)
            if strategy=="direct" or (strategy=="skip" and model=="M12"):
                control = ref[code if strategy=="direct" else "D1-P35"]
                require(all(r[k]==float(control[k]) for k in ("net","trades","dd_pct")),"Changed control")
            extra = [t for t in b.ledger if t["period"]==BREAKOUT]
            require(all(t["tier"]<=1.75+EPS and not t["strong"]for t in extra),"Inherited flag")
            yield dict(phase=phase,cost=cost,sample=sample,model=model,rule=strategy,
                       sessions=r["sessions"],trades=r["trades"],net=r["net"],dd_pct=r["dd_pct"],
                       entries=len(extra),wins=sum(t["usd"]>0 for t in extra),
                       entry_net=round(sum(t["usd"] for t in extra),6))


def candles():
    sim.init()
    h = read("history")
    for phase in ("older","early","base","late"):
        if phase=="older":
            inputs = streams(past.history(np.load(past.CACHE,allow_pickle=False))[0])
            a,z = past.START,past.END
        if phase=="early":
            inputs,a,z = streams(engine(early(),JULY)),EXT_START,JULY
        if phase=="base":
            inputs,a,z = streams(engine(sim.SOURCE.bars,EXT_END)),EXT_START,EXT_END
        if phase=="late":
            a = JULY
        for cost,opts in sim.COSTS.items():
            ref = {t["code"]:t for t in h if t["phase"]==phase and t["cost"]==cost}
            yield from trial(inputs,a,z,phase,cost,opts,ref)


def quotes():
    raw = source()
    bars,clock = build(*raw,range(15),raw[2],TICK_START)
    inputs = streams(engine(bars,FINAL))
    tape = read("quotes/fixed")+read("quotes/delay")
    minutes = inputs[0]["time"]
    labels = {int(t):stamp(t) for t in minutes}
    for i,delays in [("",None),*schedules(minutes)]:
        for cost,mode in (("base","main"),("stress","stress")):
            opts = dict(settings(mode),clock=clock)
            key = mode
            if i:
                opts["schedule"] = Schedule(delays,labels)
                key = "jitter" if mode=="main" else "jitter_stress"
            ref = {t["code"]:t for t in tape if t["scenario"]==key and t["sample"]==str(i)}
            yield from trial(inputs,TICK_START,FINAL,"variable"if i else "quotes",cost,opts,ref,i)


if __name__=="__main__":
    rows = list(candles())
    print("Candle accounts",len(rows),flush=True)
    rows.extend(quotes())
    require(len(rows)==828,"Retest coverage")
    save("retest",rows)
    summary = []
    for k in dict.fromkeys((t["phase"],t["cost"],t["model"],t["rule"])for t in rows):
        fields = dict(zip(("phase","cost","model","rule"),k))
        g = [t for t in rows if all(t[name]==v for name,v in fields.items())]
        summary.append(dict(**fields,runs=len(g),positive=sum(t["net"]>0 for t in g),
            **{field:round(median(t[field]for t in g),6) for field in ("trades","net","dd_pct","entries","wins","entry_net")}))
    save("retest-summary",summary)
    print(len(rows),"accounts,",len(summary),"groups")
