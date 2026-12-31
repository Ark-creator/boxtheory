"""Exposure tests on paired synthetic 42-session price histories."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from concurrent.futures import ProcessPoolExecutor
from statistics import median
import numpy as np
import m1_j18turn as turn
import m1_faswitch as previous_switch
import m1_g15exit as control
import m1_entryguard as entries
from m1_qexposure import control as previous_sizing,parent,Book,run,read,save,panel,require,DAY,stamp,prepare,j
import m1_u04future as paths
from m1_u04future import sim,market,START,END,HALF,REGIMES,engine
from m1_scenarios_market import SEED,PRICES,DAYS
from m1_u04blend_long import JULY,init as long_init

FIRST = 340000
SECOND = 341000


class Watched(paths.Monitored,Book):
    pass

def draw(src,rep):
    import m1_j18guard as old
    used = {(x["dates"].split()[0],x["dates"].split()[21])for x in old.read("prices")+control.old.read("prices")+turn.read("prices")+previous_switch.read("prices")+control.read("prices")+entries.read("prices")+previous_sizing.read("prices") if x["design"]=="long"}
    # Match the original calendar weekday of the first bar of each 21-session segment.
    starts = [i for i in range(106,len(src.slices)-20) if src.slices[i]["time"][0]>=JULY]
    pairs = [(i,j)for i in starts for j in starts if abs(i-j)>=21 and
             all((src.slices[k]["time"][0]//DAY-DAYS[d])%7==0 for d,k in [(0,i),(21,j)])]
    previous = {(x['first'],x['second'])for x in j.read('long-draws')+j.prior.read('long-draws')}
    labels = {i:stamp(src.slices[i]['time'][0])[:10]for i in starts}
    pairs = [(a,b)for a,b in pairs if (labels[a],labels[b])not in previous|used]
    rng = np.random.default_rng([SEED,SECOND,2])
    subset = rng.choice(len(pairs),size=16,replace=False)
    a,b = pairs[int(subset[rep-SECOND])]
    indices = np.r_[a:a+21,b:b+21]
    pieces = [src.slices[i] for i in indices]
    require(len(set(indices))==42 and min(part["time"][0]for part in pieces)>=JULY,"Block leak")
    raw = np.concatenate(pieces)
    n = np.array(list(map(len,pieces)))
    day = np.repeat(np.arange(42),n)
    first = np.cumsum(n)-n
    prev = np.r_[0.,raw["close"][:-1]]
    prev[first] = src.before[indices]
    delta = np.log(np.stack([raw[k] for k in PRICES])/prev)
    raw["time"] = DAYS[day]*DAY + raw["time"]%DAY
    return raw,delta,day,n,first,indices



def play(job):
    return play_batch(job,FIRST,SECOND,draw)


def play_batch(job,first,second,long_draw):
    rep,k,codes = job
    src = sim.SOURCE
    long = rep>=second
    plan = long_draw(src,rep) if long else src.draw(rep)
    m,changes = market(src,plan,rep,k)
    data = prepare(engine(src.frames(m),END))
    test_prefix = rep in (first,second)
    if test_prefix:
        prefix = prepare(engine(src.frames(m[m["time"]<HALF]),HALF))
    tag = dict(design="long" if long else "short",draw=rep,regime=REGIMES[k])
    manifest = dict(**tag,sha256=sim.fingerprint(m),dates=" ".join(
        stamp(src.slices[i]["time"][0])[:10] for i in plan[-1]),changes=changes)
    rows = []
    for code in codes:
        for cost,opts in sim.COSTS.items():
            t,curve,tr = paths.replay(data,"P35",cost,runner=run,model=code.split("-")[0],book_type=Watched)
            require(t["stopout"] or all(not x["ceiling"] or x["gross_at_order"]<=x["ceiling"]+1e-6 for x in tr),"Exposure")
            if test_prefix and not t["stopout"]:
                snap,b = run(*prefix,code,START,HALF,**opts)
                require(b.ledger==[x for x in tr if x["opened"]<HALF] and
                        abs(snap["balance"]-curve[20])<1e-5,"Early order changed")
            rows.append(dict(**tag,code=code,**t,
                             raised=sum(x["ceiling"]>4 for x in tr),
                             discounted=sum(x["factor"]<1 for x in tr),
                             drive=sum(x["branch"]=="drive" for x in tr),
                             drive_net=round(sum(x["usd"] for x in tr if x["branch"]=="drive"),6),
                             tightened=sum(x["sl"]!=x["original_sl"] for x in tr),
                             over_original=sum(t["gross_at_order"]>4*t["factor"]+1.e-6 for t in tr),
                             trimmed=sum(t["factor"]<t["original_factor"] for t in tr),
                             flagged=sum(bool(x["flags"])for x in tr),
                             above_four=sum(x["gross_at_order"]>4.000001 for x in tr)))
    return manifest,rows


def summaries(rows):
    out = []
    for design,n in (("short",32),("long",16)):
        for cost in sim.COSTS:
            for regime in ("All",*REGIMES):
                groups = {}
                for code in panel():
                    g = {r["draw"]*12+REGIMES.index(r["regime"]):r for r in rows if r["design"]==design
                         and r["cost"]==cost and r["code"]==code and regime in ("All",r["regime"])}
                    groups[code] = g
                    require(len(g)==n*(12 if regime=="All" else 1),"Unpaired group")
                for code,g in groups.items():
                    family = parent(code.split("-")[0])
                    ref = groups[family+"-P35"]
                    require(g.keys()==ref.keys(),"Mismatched path identifiers")
                    net = [r["net"]for r in g.values()]
                    dd = [r["dd_pct"]for r in g.values()]
                    diffs = [r["net"]-ref[i]["net"] for i,r in g.items()]
                    lower = [r["dd_pct"]<ref[i]["dd_pct"] for i,r in g.items()]
                    out.append(dict(design=design,cost=cost,regime=regime,code=code,runs=len(g),
                        positive=sum(t>0 for t in net),both=sum(min(t["first_net"],t["second_net"])>0
                        for t in g.values()),inactive=sum(t["trades"]==0 for t in g.values()),
                        median=round(median(net),6),worst=min(net),best=max(net),
                        median_dd=round(median(dd),6),max_dd=max(dd),
                        worst_trade=min(t["worst_ticket_pct"]for t in g.values()),
                        over4=sum(t["losses_over4"]>0 for t in g.values()),
                        max_flat=max(t["peak_flat"]for t in g.values()),stopouts=sum(t["stopout"] for t in g.values()),
                        median_change=round(median(diffs),6),higher_net=sum(v>0 for v in diffs),
                        ahead_x48=sum(t["net"]>groups[family+"X48-P35"][i]["net"]for i,t in g.items()),
                        lower_dd=sum(lower),joint=sum(a>0 and b for a,b in zip(diffs,lower))))
    return out


if __name__=="__main__":
    manifests,rows = [],[]
    codes = panel()
    for first,n,init in ((FIRST,32,sim.init),(SECOND,16,long_init)):
        jobs = [(rep,k,codes)for rep in range(first,first+n)for k in range(12)]
        with ProcessPoolExecutor(6,initializer=init) as pool:
            for m,results in pool.map(play,jobs):
                manifests.append(m)
                rows.extend(results)
                if len(manifests)%96==0:
                    print(len(manifests),"paired prices",flush=True)
    hashes = {t["sha256"]for t in manifests}
    previous = {r["sha256"] for name in ("draws","long-draws","followup-draws","exits-draws",
                                         "early-draws") for r in j.read(name)}
    import m1_j18guard as past
    previous.update(r["sha256"] for r in past.read("prices")+control.old.read("prices")+turn.read("prices")+previous_switch.read("prices")+control.read("prices")+entries.read("prices")+previous_sizing.read("prices"))
    require(len(hashes)==len(manifests)==576 and not hashes.intersection(previous)
            and len(rows)==17280,"Duplicate or missing price histories")
    save("prices",manifests)
    save("results",rows)
    save("summary",summaries(rows))
