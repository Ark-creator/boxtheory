"""Offline 42-session paired draw tests for the adaptive U04/E03Q comparison."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from statistics import median
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__ in ("__main__","__mp_main__"):
    def local_only(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline price replays only")
    sys.addaudithook(local_only)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"

import numpy as np
import m1_j18guard as old
import m1_j18turn as turn
import m1_faswitch as switch
import m1_g15exit as exits
import m1_entryguard as entries
import m1_qualitysize as sizing
import m1_qexposure as exposure
import m1_u04future as paths
from m1_u04future import sim,market,START,END,HALF,REGIMES,engine
from m1_scenarios_market import SEED,PRICES,DAYS
from m1_u04blend_long import JULY,init as long_init
from m1_ueadaptive import Book,run,save,panel,require,DAY,stamp,prepare,j,BENCH,NEW

FIRST,SECOND = 342000,343000
CONTROLS = {"U04":exits,"E03Q":sizing}


class Watched(paths.Monitored,Book):
    pass


@lru_cache(maxsize=1)
def archived():
    hashes,dates,pairs = set(),set(),set()
    for study in (old,exits.old,turn,switch,exits,entries,sizing,exposure):
        for r in study.read("prices"):
            hashes.add(r["sha256"])
            dates.add(r["dates"])
            if r["design"]=="long":
                d = r["dates"].split()
                pairs.add((d[0],d[21]))
    for tag in ("draws","long-draws","followup-draws","exits-draws","early-draws"):
        hashes.update(r["sha256"] for r in j.read(tag))
    for study in (j,j.prior):
        for r in study.read("long-draws"):
            pairs.add((r["first"],r["second"]))
            hashes.add(r["sha256"])
    return hashes,dates,pairs


@lru_cache(maxsize=1)
def pairs(src):
    """Unused non-overlapping pairs, preserving the weekday at each block start."""
    used = archived()[2]
    starts = [i for i in range(106,len(src.slices)-20) if src.slices[i]["time"][0]>=JULY]
    labels = {i:stamp(src.slices[i]["time"][0])[:10] for i in starts}
    choices = [(a,b) for a in starts for b in starts if abs(a-b)>=21
               and (labels[a],labels[b]) not in used and all(
               (src.slices[i]["time"][0]//DAY-DAYS[k])%7==0 for k,i in ((0,a),(21,b)))]
    require(len(choices)>=16,"Insufficient unused block pairs")
    rng = np.random.default_rng([SEED,SECOND,2])
    return [choices[int(k)] for k in rng.choice(len(choices),size=16,replace=False)]


def draw(src,rep):
    # Give the pre-July warmup a contiguous synthetic calendar. Only the
    # timestamps move. The archived return blocks remain on their source dates.
    shift = int(START-JULY)
    require(shift==25*7*DAY,"Unexpected calendar offset")
    if src.bars["D1"]["time"][-1]<JULY:
        for frame in ("H1","H4","D1"):
            bars = src.bars[frame]
            require(np.all(bars["time"]<JULY),"Warmup dates")
            shifted = bars.copy()
            shifted["time"] += shift
            src.bars[frame] = shifted
    require(src.bars["D1"]["time"][-1]+DAY==START,"Daily alignment")
    a,b = pairs(src)[rep-SECOND]
    indices = np.r_[a:a+21,b:b+21]
    pieces = [src.slices[i] for i in indices]
    require(len(set(indices))==42 and min(part["time"][0]for part in pieces)>=JULY,"Block overlap")
    raw = np.concatenate(pieces)
    n = np.array(list(map(len,pieces)))
    day = np.repeat(np.arange(42),n)
    first = np.cumsum(n)-n
    prev = np.r_[0.,raw["close"][:-1]]
    prev[first] = src.before[indices]
    delta = np.log(np.stack([raw[k] for k in PRICES])/prev)
    raw["time"] = DAYS[day]*DAY+raw["time"]%DAY
    return raw,delta,day,n,first,indices


def compare(source,code,cost,target,ledger,data):
    base,b = source.run(*data,code,START,END,**sim.COSTS[cost])
    require(all(abs(base[k]-target[k])<1.e-5 for k in ("trades","net","dd_pct","peak_flat")),
            "Changed control totals")
    fields = ("opened","closed","side","entry","exit","lots","usd","sl","tp","original_sl",
              "gross_at_order","tier","factor","ceiling")
    require(len(ledger)==len(b.ledger) and all(t[k]==u[k] for t,u in zip(ledger,b.ledger)
            for k in fields),"Changed control fills")


def play(job):
    rep,k,codes = job
    src = sim.SOURCE
    long = rep>=SECOND
    plan = draw(src,rep) if long else src.draw(rep)
    m,changes = market(src,plan,rep,k)
    study = engine(src.frames(m),END)
    expected = DAYS
    days,counts = np.unique(m["time"][study.f.i]//DAY,return_counts=True)
    require(np.array_equal(expected,days) and np.all(counts==600),"Decision coverage")
    data = prepare(study)
    sample = rep in (FIRST,SECOND)
    if sample:
        prefix = prepare(engine(src.frames(m[m["time"]<HALF]),HALF))
        refs = {name:source.prepare(study) for name,source in CONTROLS.items()}
    tag = dict(design="long" if long else "short",draw=rep,regime=REGIMES[k],
               sha256=sim.fingerprint(m))
    manifest = dict(**tag,decision_sessions=len(days),dates=" ".join(stamp(src.slices[i]["time"][0])[:10] for i in plan[-1]),
                    changes=changes)
    rows = []
    for code in codes:
        name = code.split("-")[0]
        for cost,opts in sim.COSTS.items():
            t,curve,tr = paths.replay(data,"P35",cost,runner=run,model=name,book_type=Watched)
            require(all((x["ceiling"] is None or x["gross_at_order"]<=x["ceiling"]+1.e-6)
                        and x["side"]*(x["sl"]-x["original_sl"])>=-1.e-7
                        and (x["trail_eligible"] or x["sl"]==x["original_sl"])
                        for x in tr),"Exposure or stop constraint")
            prefix_check = sample and (not t["stopout"] or t["stop_session"]>21)
            control_check = sample and not t["stopout"] and name in CONTROLS
            if prefix_check:
                snap,b = run(*prefix,code,START,HALF,**opts)
                require(b.ledger==[x for x in tr if x["opened"]<HALF] and
                        abs(snap["balance"]-curve[20])<1.e-5,"Early order changed")
            if control_check:
                compare(CONTROLS[name],code,cost,t,tr,refs[name])
            attack = [x for x in tr if x["route"]=="attack"]
            defend = sum(x["route"]=="defend" for x in tr)
            reduce = sum(x["route"]=="reduce" for x in tr)
            require(len(attack)+defend+reduce==len(tr),"Unknown order classification")
            rows.append(dict(**tag,code=code,model=name,**t,
                         prefix_check=int(prefix_check),control_check=int(control_check),
                         attacks=len(attack),attack_net=round(sum(x["usd"] for x in attack),6),
                         defend=defend,reduce=reduce,braked=sum(x["brake"]<1 for x in tr),
                         tightened=sum(x["sl"]!=x["original_sl"] for x in tr),
                         above_four=sum(x["gross_at_order"]>4.000001 for x in tr)))
    return manifest,rows


def summaries(rows):
    out = []
    accounts = {}
    for t in rows:
        key = t["model"],t["cost"],t["design"],t["draw"],t["regime"]
        require(key not in accounts,"Duplicate account path")
        accounts[key] = t
    for design,n in (("All",48),("short",32),("long",16)):
        for regime in ("All",*REGIMES):
            keys = sorted({(d,i,r) for _,_,d,i,r in accounts
                           if design in ("All",d) and regime in ("All",r)})
            require(len(keys)==n*(12 if regime=="All" else 1),"Missing path")
            for model in (*BENCH,*NEW):
                a,b = [[accounts[(model,c,*k)] for k in keys] for c in ("base","stress")]
                values = [t["net"] for t in a]
                high = [t["net"] for t in b]
                def avgmid(x):
                    return round(median(x),6)
                s = dict(model=model,code=model+"-P35",design=design,regime=regime,runs=len(keys),
                    positive=sum(v>0 for v in values),high_positive=sum(v>0 for v in high),
                    both_costs=sum(min(v,w)>0 for v,w in zip(values,high)),
                    halves_both_costs=sum(min(t[f] for t in pair for f in ("first_net","second_net"))>0
                                          for pair in zip(a,b)),
                    median=avgmid(values),high_median=avgmid(high),
                    worst_dd=max(t["dd_pct"] for t in a+b),worst_net=min(values+high),
                    min_base=min(values),best_base=max(values),max_flat=max(t["peak_flat"] for t in a+b),
                    hits=sum(t["peak_flat"]>=4000 for t in a+b),
                    hit_paths=sum(max(t["peak_flat"] for t in pair)>=4000 for pair in zip(a,b)),
                    stopouts=sum(t["stopout"] for t in a+b))
                for cost,group in (("base",a),("stress",b)):
                    s[cost+"_halves"] = sum(min(t["first_net"],t["second_net"])>0 for t in group)
                    s[cost+"_max_dd"] = max(t["dd_pct"] for t in group)
                    for field in ("attacks","attack_net","trades","dd_pct"):
                        s[cost+"_median_"+field] = avgmid(t[field] for t in group)
                    s[cost+"_attack_paths"] = sum(t["attacks"]>0 for t in group)
                    s[cost+"_inactive"] = sum(t["trades"]==0 for t in group)
                for ref in ("E03Q","U04","UEdef"):
                    better = []
                    for cost,group in (("base",a),("stress",b)):
                        alt = [accounts[(ref,cost,*k)] for k in keys]
                        shifts = [t["net"]-r["net"] for t,r in zip(group,alt)]
                        lower = [t["dd_pct"]<r["dd_pct"] for t,r in zip(group,alt)]
                        prefix = cost+"_vs_"+ref+"_"
                        s[prefix+"median_change"] = avgmid(shifts)
                        s[prefix+"higher_net"] = sum(x>0 for x in shifts)
                        s[prefix+"lower_dd"] = sum(lower)
                        s[prefix+"joint"] = sum(x>0 and flag for x,flag in zip(shifts,lower))
                        better.append(shifts)
                    s["ahead_both_"+ref] = sum(min(a,b)>0 for a,b in zip(*better))
                out.append(s)
    return out


def main():
    manifests,rows = [],[]
    codes = panel()
    require(len(codes)==5 and set(codes)=={n+"-P35" for n in (*BENCH,*NEW)},"Unexpected models")
    require(set(sim.COSTS)=={"base","stress"} and sim.GOAL==4000,"Changed assumptions")
    prior,dates,_ = archived()
    for first,n,init in ((FIRST,32,sim.init),(SECOND,16,long_init)):
        jobs = [(rep,k,codes) for rep in range(first,first+n) for k in range(12)]
        with ProcessPoolExecutor(4,initializer=init) as pool:
            for manifest,results in pool.map(play,jobs):
                require(manifest["dates"] not in dates and manifest["sha256"] not in prior,
                        "Earlier draw sequence or path repeated")
                manifests.append(manifest)
                rows.extend(results)
                if len(manifests)==1 or len(manifests)%48==0:
                    print(len(manifests),"of 576 paired prices",flush=True)
    require(len({m["sha256"] for m in manifests})==len(manifests)==576 and len(rows)==5760,
            "Duplicate or missing price histories")
    require(len({m["dates"] for m in manifests})==len({(m["draw"],m["dates"]) for m in manifests})==48,
            "Overlapping draws")
    require(sum(t["prefix_check"] for t in rows)==240 and sum(t["control_check"] for t in rows)==96,
            "Missing prefix or reference comparison")
    summary = summaries(rows)
    require(len(summary)==195,"Missing summary")
    save("prices",manifests)
    save("results",rows)
    save("summary",summary)
    for s in summary[:5]:
        print(s["model"],s["both_costs"],s["median"],s["high_median"],s["worst_dd"],s["hits"],flush=True)


if __name__=="__main__":
    main()
