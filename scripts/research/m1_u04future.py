"""Fresh paired synthetic M1 gold scenarios. No broker calls or live execution."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import m1_scenarios as sim
import numpy as np
import m1_exposure4 as original
from m1_lab import DAY,ROOT,require,engine,EXT_START,EXT_END
from m1_scenarios_market import validate,DAYS,START,PRICES,SEED

DOC = ROOT/"docs/research/m1-u04future-mt5-2026-12-27"
PROFILES = ("P20","P35","P40")
REGIMES = ("Mixed blocks","Upward pressure","Downward pressure","Rally then decline",
           "Decline then rally","Quiet range","Fast whipsaw","Alternating volatility",
           "Jump and recoil","Jump and continuation","Quiet then breakout","Random direction")
FIRST,N = 271000,64
END = int(DAYS[-1]+1)*DAY
HALF = int(DAYS[21])*DAY


def save(name,rows):
    sim.pace.save(name,rows,DOC)


def read(name):
    return sim.pace.read(name,DOC)


def market(source,draw,rep,k):
    raw,r,day,size,first,ix = draw
    m = raw.copy()
    x = r.copy()
    rng = np.random.default_rng([SEED,rep,410])
    changes = []
    if k in (1,2,3,4):
        drift = (.0045 if k<3 else .0065)*(1 if k in (1,3) else -1)
        x *= .8
        x[3] += drift*(np.where(day<21,1,-1) if k>=3 else 1)/size[day]
    elif k in (5,6):
        window,scale = (240,.55) if k==5 else (35,1.45)
        x *= scale
        walk = np.r_[0.,np.cumsum(x[3])]
        x[3,window:] -= (walk[window:-1]-walk[:-window-1])/window
    elif k==7:
        x *= np.where(day//7%2==0,.55,1.6)
    elif k in (8,9):
        for d in range(0,42,5):
            j = int(rng.integers(d,min(42,d+5)))
            minute = int(rng.integers(10*60,18*60))
            when = DAYS[j]*DAY+minute*60
            i = int(m["time"].searchsorted(when))
            jump = rng.choice([-1.,1.])*rng.uniform(.0065,.014)
            wait = int(rng.integers(5,30))
            require(m["time"][i]==when and day[i+wait]==j,"Gap clock")
            x[:,i] += jump
            x[:,i+wait] += jump*(-.70 if k==8 else .35)
            changes.append(f"{j+1}/{minute}/{jump:.9f}/{wait}")
    elif k==10:
        x *= np.where(day<21,.55,1.25)
        direction = 1 if rep%2==0 else -1
        x[3] += np.where(day<21,0.,direction*.006/size[day])
    elif k==11:
        x *= rng.choice([-1.,1.],size=len(day))
    else:
        require(k==0,"Regime")
    y = np.round(source.last*np.exp(x+np.r_[0.,x[3,:-1].cumsum()]),2)
    m["open"],m["close"] = y[0],y[3]
    m["high"],m["low"] = y.max(axis=0),y.min(axis=0)
    validate(m)
    return m," ".join(changes)


class StopOut(Exception):
    pass


class Monitored(original.Book):
    def step(self,minute,*args,**kw):
        self.current_minute = minute
        return super().step(minute,*args,**kw)

    def mark(self,values):
        try:
            super().mark(values)
        except ValueError as exc:
            if "Potential 20% stop-out" not in str(exc):
                raise
            raise StopOut(self,self.current_minute,float(np.min(values)),self.margin()) from exc


def replay(data,p,cost,*,runner=original.run,model="U04",book_type=Monitored):
    flag,at,mark,margin = False,0,None,None
    try:
        r,b = runner(*data,model+"-"+p,START,END,book_type=book_type,**sim.COSTS[cost])
        peak,trough = b.drawdown_pair
        require(abs(100*(peak-trough)/peak-r["dd_pct"])<1.e-5 and r["sessions"]==42,"Equity check")
    except StopOut as stop:
        b,minute,mark,margin = stop.args
        flag = True
        at = 1+DAYS.tolist().index(minute//DAY)
        require(mark<=.2*margin,"Unexpected stop-out")
    tr = b.ledger
    if flag:
        tr = [t for t in tr if t["closed"]//DAY<minute//DAY]
    curve,high,hit = sim.account(tr,DAYS)
    if flag:
        curve[at-1:] = 0.
    else:
        require(abs(curve[-1]-r["balance"])<1e-5 and abs(high-r["peak_flat"])<1e-5,"Ledger")
    require(all(abs(t["usd"]-t["lots"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<1e-6
                for t in tr),"Trade cash mismatch")
    buys = [t["usd"] for t in tr if t["side"]==1]
    sells = [t["usd"] for t in tr if t["side"]==-1]
    one = round(float(curve[20]),6)
    final = round(float(curve[-1]),6)
    detail = dict(profile=p,cost=cost,net=round(final-1000,6),balance=final,
               dd_pct=100. if flag else r["dd_pct"],trades=len(tr),
               first_net=round(one-1000,6),second_net=round(final-one,6),
               peak_flat=round(high,6),first_hit_day=hit,
               stopout=int(flag),stop_session=at,failed_mark=mark,failed_margin=margin,
               buys=len(buys),sells=len(sells),buy_net=round(sum(buys),6),sell_net=round(sum(sells),6),
               gross_max=round(max((t["gross_at_order"] for t in tr),default=0),6),
               worst_ticket_pct=round(min((t["realized_pct"] for t in tr),default=0),6),
               losses_over4=sum(t["realized_pct"]< -4.-1e-7 for t in tr),
               gap_stops=sum(t["reason"]=="stop" and t["side"]*(t["exit"]-t["original_sl"])+b.slip< -1.e-7 for t in tr),
               fee_spread_slip=round(sum(t["friction"] for t in tr),6))
    return detail,curve.round(6).tolist(),tr


def path(job):
    rep,k = job
    src = sim.SOURCE
    draw = src.draw(rep)
    m,changes = market(src,draw,rep,k)
    bars = src.frames(m)
    study = engine(bars,END)
    require(len(study.f.i)==42*600,"Missing M1 decisions")
    data = original.prepare(study)
    path_id = (rep-FIRST)*len(REGIMES)+k+1
    gold = 100*m["close"][np.r_[draw[4][1:],len(m)]-1]/src.last
    tag = dict(path=path_id,draw=rep,regime=REGIMES[k])
    manifest = dict(**tag,sha256=sim.fingerprint(m),block_starts=" ".join(map(str,draw[5][::5])),
                    shocks=changes)
    series,rows = {},[]
    if rep==FIRST:
        short = original.prepare(engine(src.frames(m[m["time"]<HALF]),HALF))
    for cost in sim.COSTS:
        for p in PROFILES:
            row,curve,tr = replay(data,p,cost)
            if rep==FIRST and (not row["stopout"] or row["stop_session"]>21):
                old,b = original.run(*short,"U04-"+p,START,HALF,**sim.COSTS[cost])
                require(b.ledger==[t for t in tr if t["opened"]<HALF] and
                        abs(old["balance"]-curve[20])<1e-5,"Truncated history changed")
            series[p+"_"+cost] = curve
            rows.append(dict(**tag,**row,gold_pct=round(float(gold[-1])-100,6),
                        gold_first_pct=round(float(gold[20])-100,6)))
    daily = [dict(path=path_id,session=i+1,gold=round(float(q),6),
                  **{key:v[i] for key,v in series.items()})for i,q in enumerate(gold)]
    return rows,daily,manifest


def controls():
    src = sim.Source()
    data = original.prepare(engine(src.bars,EXT_END))
    refs = {(t["profile"],t["phase"]):t for t in original.read("history") if t["model"]=="U04"}
    flat = src.draw(FIRST)[0].copy()
    for key in PRICES:
        flat[key] = src.last
    unchanged = original.prepare(engine(src.frames(flat),END))
    checked = []
    for p in PROFILES:
        for cost,opts in sim.COSTS.items():
            r,_ = original.run(*data,"U04-"+p,EXT_START,EXT_END,book_type=Monitored,**opts)
            require(all(r[k]==float(refs[p,cost][k]) for k in ("net","dd_pct","trades")),"Control")
            check,curve,_ = replay(unchanged,p,cost)
            require(check["trades"]==0 and all(x==1000 for x in curve),"Flat market")
            checked.append(dict(test="archive",cost=cost,**r))
    save("controls",checked)
    print("Archive and flat controls verified",flush=True)


def main(workers):
    jobs = [(rep,k) for rep in range(FIRST,FIRST+N) for k in range(len(REGIMES))]
    rows,daily,manifest = [],[],[]
    with ProcessPoolExecutor(workers,initializer=sim.init) as pool:
        for i,(rs,ds,item) in enumerate(pool.map(path,jobs),1):
            rows.extend(rs)
            daily.extend(ds)
            manifest.append(item)
            if i%96==0 or i==12:
                print(i,"of",len(jobs),"paths",flush=True)
    hashes = {x["sha256"] for x in manifest}
    require(len(hashes)==len(jobs) and not hashes.intersection(r["sha256"] for r in original.read("draws")),
            "Repeated market")
    save("draws",manifest)
    save("results",rows)
    save("daily",daily)
    print("Accounts",len(rows),"stop-outs",sum(r["stopout"] for r in rows),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=8)
    parser.add_argument("--controls",action="store_true")
    args = parser.parse_args()
    if args.controls:
        controls()
    else:
        main(args.workers)
