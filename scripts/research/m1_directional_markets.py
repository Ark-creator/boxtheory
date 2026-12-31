"""Compare directional gold strategies on 576 paired 42-session price histories."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import median
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
if __name__ in ("__main__","__mp_main__"):
    def offline(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline price replays only")
    sys.addaudithook(offline)
    os.environ["OPENBLAS_NUM_THREADS"] = "1"

import numpy as np
import m1_levelentry_markets as q
from m1_u04select_confirm import recent as earlier
import m1_u04select_guard as primary
from m1_directional import Book,run,save,panel,require,DAY,stamp,prepare,parent,BENCH,NEW,LIMITS

FIRST,SECOND = 352000,353000
SETUPS = ("reversal","retest","trend","original","pullback")


class Watched(q.paths.Monitored,Book):
    pass


def recent():
    yield from primary.read("prices")
    yield from earlier()


def long_init():
    # Use the earlier calendar correction and block sampler. Configure only
    # the worker process, excluding both entry studies and both U04 batches.
    q.long_init()
    q.SECOND = SECOND
    used = q.archived()[2]
    for row in recent():
        if row["design"]=="long":
            d = row["dates"].split()
            used.add((d[0],d[21]))


def play(job):
    rep,k = job
    src = q.sim.SOURCE
    long = rep>=SECOND
    draw = q.draw(src,rep) if long else src.draw(rep)
    m,changes = q.market(src,draw,rep,k)
    study = q.engine(src.frames(m),q.END)
    days,n = np.unique(m["time"][study.f.i]//DAY,return_counts=True)
    require(np.array_equal(days,q.DAYS) and np.all(n==600),"Decision coverage")
    data = prepare(study)
    sample = rep in (FIRST,SECOND)
    if sample:
        prefix = prepare(q.engine(src.frames(m[m["time"]<q.HALF]),q.HALF))
        reference = primary.prepare(study)
    tag = dict(design="long" if long else "short",draw=rep,
               regime=q.REGIMES[k],sha256=q.sim.fingerprint(m))
    manifest = dict(**tag,decision_sessions=len(days),changes=changes,
                    dates=" ".join(stamp(src.slices[i]["time"][0])[:10] for i in draw[-1]))
    rows = []
    for code in panel():
        name = code.split("-")[0]
        for cost,opts in q.sim.COSTS.items():
            t,curve,tr = q.paths.replay(data,"P35",cost,runner=run,model=name,book_type=Watched)
            require(all(x["opened"]%DAY//3600 in (9,10,11,15,16,17,18)
                        and x["gross_at_order"]<=x["ceiling"]+1.e-6
                        and x["ceiling"]<=LIMITS[name]+1.e-6
                        and x["side"]*(x["sl"]-x["original_sl"])>=-1.e-7
                        and (x["trail_eligible"] or x["sl"]==x["original_sl"])
                        for x in tr),"Order outside trading hours, exposure or exit rules")
            check = sample and (not t["stopout"] or t["stop_session"]>21)
            control = sample and name in BENCH and not t["stopout"]
            if check:
                snap,b = run(*prefix,code,q.START,q.HALF,**opts)
                require(b.ledger==[x for x in tr if x["opened"]<q.HALF] and
                        abs(snap["balance"]-curve[20])<1.e-5,"Earlier trades changed")
            if control:
                q.old.compare(primary,code,cost,t,tr,reference)
            inactive = not tr and not t["stopout"]
            if inactive:
                require(t["net"]==t["dd_pct"]==0 and all(y==1000 for y in curve),"Idle change")
            attack = [x for x in tr if x["route"]=="attack"]
            selected = [x for x in tr if x["selected"]]
            buy_days = {x["opened"]//DAY for x in tr if x["side"]==1}
            sell_days = {x["opened"]//DAY for x in tr if x["side"]==-1}
            setups = {k:0 for k in SETUPS}
            for x in tr:
                setups[x["setup_type"]] += 1
            require((name!="BuyOnly" or not sell_days) and (name!="SellOnly" or not buy_days),
                    "Unexpected direction")
            require(t["buys"]+t["sells"]==len(tr) and
                    (t["stopout"] or abs(t["buy_net"]+t["sell_net"]-t["net"])<2.e-6),
                    "Buy and sell ledgers do not reconcile")
            rows.append(dict(**tag,code=code,model=name,parent="E03Q",execution_parent=parent(name),**t,**setups,
                buy_sessions=len(buy_days),sell_sessions=len(sell_days),
                both_sides_sessions=len(buy_days&sell_days),
                inactive=int(inactive),active_sessions=len({x["opened"]//DAY for x in tr}),
                prefix_check=int(check),control_check=int(control),
                strong=sum(bool(x["strong"]) for x in tr),
                selected=len(selected),selected_net=round(sum(x["usd"] for x in selected),6),
                attacks=len(attack),attack_net=round(sum(x["usd"] for x in attack),6),
                tightened=sum(x["sl"]!=x["original_sl"] for x in tr),
                above_four=sum(x["gross_at_order"]>4.000001 for x in tr)))
    return manifest,rows


def mid(values):
    return round(median(values),6)


def summaries(rows):
    accounts = {(r["model"],r["cost"],r["sha256"]):r for r in rows}
    require(len(accounts)==len(rows),"Duplicate ledger")
    tags = {r["sha256"]:(r["design"],r["regime"]) for r in rows}
    out = []
    for design,n in (("All",48),("short",32),("long",16)):
        for regime in ("All",*q.REGIMES):
            ids = [i for i,(d,g) in tags.items() if design in ("All",d) and regime in ("All",g)]
            require(len(ids)==n*(12 if regime=="All" else 1),"Coverage")
            for name in (*BENCH,*NEW):
                ref = "E03Q"
                a,b = [[accounts[name,c,i] for i in ids] for c in ("base","stress")]
                s = dict(model=name,code=name+"-P35",design=design,regime=regime,parent=ref,
                    runs=len(ids),positive=sum(x["net"]>0 for x in a),
                    high_positive=sum(y["net"]>0 for y in b),
                    inactive_both=sum(x["inactive"] and y["inactive"] for x,y in zip(a,b)),
                    active_both=sum(not (x["inactive"] or y["inactive"]) for x,y in zip(a,b)),
                    both_costs=sum(min(x["net"],y["net"])>0 for x,y in zip(a,b)),
                    halves_both_costs=sum(min(t[f] for t in pair for f in ("first_net","second_net"))>0
                                          for pair in zip(a,b)),
                    median=mid(x["net"] for x in a),high_median=mid(y["net"] for y in b),
                    worst_dd=max(t["dd_pct"] for t in a+b),worst_net=min(t["net"] for t in a+b),
                    min_base=min(t["net"] for t in a),best_base=max(t["net"] for t in a),
                    max_flat=max(t["peak_flat"] for t in a+b),
                    hits=sum(t["peak_flat"]>=4000 for t in a+b),
                    hit_paths=sum(max(t["peak_flat"] for t in pair)>=4000 for pair in zip(a,b)),
                    stopouts=sum(t["stopout"] for t in a+b))
                diffs,joints = [],[]
                for cost,group in (("base",a),("stress",b)):
                    control = [accounts[ref,cost,i] for i in ids]
                    gains = [x["net"]-y["net"] for x,y in zip(group,control)]
                    lower = [x["dd_pct"]<y["dd_pct"] for x,y in zip(group,control)]
                    joint = [v>0 and flag for v,flag in zip(gains,lower)]
                    diffs.append(gains)
                    joints.append(joint)
                    s[cost+"_median_change"] = mid(gains)
                    s[cost+"_higher_net"] = sum(v>0 for v in gains)
                    s[cost+"_lower_dd"] = sum(lower)
                    s[cost+"_joint"] = sum(joint)
                    s[cost+"_halves"] = sum(min(t["first_net"],t["second_net"])>0 for t in group)
                    s[cost+"_max_dd"] = max(t["dd_pct"] for t in group)
                    s[cost+"_inactive"] = sum(t["inactive"] for t in group)
                    s[cost+"_active_flat"] = sum(not t["inactive"] and t["net"]==0 for t in group)
                    active = [t["net"] for t in group if not t["inactive"]]
                    s[cost+"_active_median"] = mid(active) if active else None
                    for key in ("buys","sells","buy_net","sell_net","buy_sessions","sell_sessions",
                                "both_sides_sessions","trades","active_sessions","dd_pct","strong",
                                "selected","selected_net","attacks","attack_net",*SETUPS):
                        s[cost+"_median_"+key] = mid(t[key] for t in group)
                    for side in ("buy","sell"):
                        s[cost+"_"+side+"_paths"] = sum(t[side+"s"]>0 for t in group)
                        s[cost+"_"+side+"_positive"] = sum(t[side+"_net"]>0 for t in group)
                    s[cost+"_selected_paths"] = sum(t["selected"]>0 for t in group)
                    s[cost+"_attack_paths"] = sum(t["attacks"]>0 for t in group)
                s["ahead_parent_both"] = sum(min(d)>0 for d in zip(*diffs))
                s["behind_parent_both"] = sum(max(d)<0 for d in zip(*diffs))
                s["active_ahead_parent_both"] = sum(min(d)>0 and not (x["inactive"] or y["inactive"])
                                                   for d,x,y in zip(zip(*diffs),a,b))
                s["joint_both"] = sum(all(d) for d in zip(*joints))
                out.append(s)
    return out


def main():
    count = len(panel())
    require(count==len(BENCH)+len(NEW) and set(panel())=={n+"-P35" for n in (*BENCH,*NEW)},"Models")
    require(set(q.sim.COSTS)=={"base","stress"} and q.sim.GOAL==4000,"Costs or goal changed")
    hashes,dates,_ = q.archived()
    prior = list(recent())
    require(len(prior)==2304,"Missing previous draws")
    hashes = hashes.union(r["sha256"] for r in prior)
    dates = dates.union(r["dates"] for r in prior)
    prices,rows = [],[]
    for start,n,init in ((FIRST,32,q.sim.init),(SECOND,16,long_init)):
        jobs = [(i,k) for i in range(start,start+n) for k in range(12)]
        with ProcessPoolExecutor(5,initializer=init) as pool:
            for price,results in pool.map(play,jobs):
                require(price["sha256"] not in hashes and price["dates"] not in dates,"Reused prices")
                prices.append(price)
                rows.extend(results)
                if len(prices)==1 or len(prices)%48==0:
                    print(len(prices),"of 576 paired prices",flush=True)
    require(len({p["sha256"] for p in prices})==len(prices)==576 and len(rows)==1152*count,"Missing path")
    require(len({p["dates"] for p in prices})==len({(p["draw"],p["dates"]) for p in prices})==48,
            "Repeated sequence")
    require(sum(t["prefix_check"] for t in rows)==48*count and sum(t["control_check"] for t in rows)==96,
            "Missing checks")
    stats = summaries(rows)
    require(len(stats)==39*count,"Missing group")
    for label,items in (("prices",prices),("results",rows),("summary",stats)):
        save(label,items)
    for s in stats[:count]:
        print(s["model"],s["both_costs"],s["median"],s["high_median"],s["worst_dd"],s["hits"],flush=True)


if __name__=="__main__":
    main()
