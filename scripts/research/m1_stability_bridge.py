"""Reconcile M1 and quote execution for three frozen gold strategies, offline."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_lab import ROOT, TICK_START, FINAL, DAY, engine, read, require, stamp, QuoteClock
from m1_frontier import prepare, run, DOC as OLD
from m1_frontier_protect import options
from m1_execution_data import frames
from m1_history_extension import DTYPE
from m1_scenarios_quotes import source, Tape, save

DOC = ROOT/"docs/research/m1-stability-mt5-2026-12-27/bridge"
MODELS = ("U04","U01B","T01A")
STEPS = (("candle",0,0,1),("fixed",0,0,1),("instant",0,0,1),
         ("check",150,0,1),("main",150,250,1),("zero",150,250,0))


class FixedSpread:
    """Use the exact same bid and timestamps. Only the synthetic ask changes."""
    def __init__(self,tape):
        self.tape = tape

    def __getitem__(self,index):
        item = self.tape[index]
        if index=="time_msc":
            return item
        return dict(time_msc=item["time_msc"],bid=item["bid"],ask=np.round(item["bid"]+.22,2))


def minute_bars(tape):
    """The broker counts the initial bid and changes in bid inside each M1 bar."""
    ms,bid,ask = (tape[k] for k in ("time_msc","bid","ask"))
    require(len(ms) and np.all(ms[1:]>ms[:-1]) and np.all(ask>=bid),"Invalid tape")
    minute = ms//60000
    first = np.flatnonzero(np.r_[True,minute[1:]!=minute[:-1]])
    last = np.r_[first[1:],len(ms)]-1
    out = np.zeros(len(first),dtype=DTYPE)
    out["time"],out["open"],out["close"] = minute[first]*60,bid[first],bid[last]
    out["high"],out["low"] = np.maximum.reduceat(bid,first),np.minimum.reduceat(bid,first)
    update = np.r_[True,bid[1:]!=bid[:-1]]
    update[first] = True
    out["tick_volume"] = np.add.reduceat(update,first)
    out["spread"] = np.rint(100*np.minimum.reduceat(ask-bid,first))
    return out


def inputs():
    archive,days,dates = source()
    bars = np.concatenate([minute_bars(d) for d in days])
    reference = archive[archive["time"]>=TICK_START]
    for field in ("time","open","high","low","close","tick_volume"):
        require(np.array_equal(reference[field],bars[field]),"MT5 reconciliation "+field)
    history = archive[(archive["time"]>=TICK_START-35*DAY)&(archive["time"]<TICK_START)]
    common = frames(np.concatenate([history,bars]),TICK_START)
    m,data = prepare(engine(common,FINAL))
    tape = Tape([(d,0,0.) for d in days])
    require(len(dates)==15 and len(tape.ms)==6416280 and
            all(data[c[:3]][1]==data["U04"][1] for c in MODELS),"Unmatched signals")
    return m,data,QuoteClock(tape),QuoteClock(FixedSpread(tape))


def simulate(m,data,clock,fixed,code,step):
    stage,pre,wire,cost = step
    book = options(code) if len(code)>3 else {}
    current = None if stage=="candle" else fixed if stage=="fixed" else clock
    r,b = run(m,data,code[:3],TICK_START,FINAL,clock=current,pre=pre,wire=wire,cost=cost,**book)
    tr = b.ledger
    require(r["sessions"]==15 and b.leverage==500 and b.initial==1000 and not b.partials and
            abs(sum(t["usd"] for t in tr)-r["net"])<1e-5 and
            abs(b.fee-.07*cost)<1e-8 and abs(b.slip-.10*cost)<1e-8,"Invalid trade economics")
    plans = data[code[:3]][1]
    if current:
        outcomes = {t["minute"]:t["decision"] for t in b.trace}
    else:
        outcomes = {t["time"]:t["decision"] for t in b.audit}
    trades = {stamp(t["opened"]):t for t in tr}
    require(len(outcomes)==len(plans) and len(trades)==len(tr)
            and set(trades)=={k for k,v in outcomes.items() if v=="opened"},"Signal accounting")
    ledger,decisions = [],[]
    for i,p in sorted(plans.items()):
        key = stamp(int(m["time"][i]))
        decisions.append(dict(code=code,stage=stage,minute=key,side=p.side,period=p.period,
                              decision=outcomes[key]))
        if key not in trades:
            continue
        t = trades[key]
        s = t["side"]
        require(p.side==s and p.period==t["period"],"Signal mismatch")
        ledger.append(dict(code=code,stage=stage,minute=key,closed=stamp(t["closed"]),side=s,
                           period=p.period,regime=t["regime"],reason=t["reason"],lots=t["lots"],
                           raw_entry=t["entry"]-s*b.slip,raw_exit=t["exit"]+s*b.slip,
                           cost_per_oz=2*b.slip+b.fee,usd=t["usd"]))
    amounts = sum(t["lots"] for t in tr)
    row = dict(code=code,stage=stage,check_ms=pre,transit_ms=wire,cost=cost,sessions=r["sessions"],
               minutes=len(m),signals=len(plans),trades=len(tr),buys=r["buys"],sells=r["sells"],
               net=r["net"],dd_pct=r["dd_pct"],fees=round(amounts*b.fee,6),
               slippage=round(amounts*2*b.slip,6),fixed_fills_before_cost=
               round(r["net"]+amounts*(2*b.slip+b.fee),6),refresh_rejects=r["refresh_rejects"])
    return row,ledger,decisions


def ticket_delta(a,b):
    """Matched ticket effects at the old size, then volume at new net per ounce."""
    require(a["side"]==b["side"] and a["period"]==b["period"],"Different trade identities")
    qty,s = a["lots"],a["side"]
    return dict(entry=qty*s*(a["raw_entry"]-b["raw_entry"]),
                exit=qty*s*(b["raw_exit"]-a["raw_exit"]),
                direct_cost=qty*(a["cost_per_oz"]-b["cost_per_oz"]),
                quantity=(b["lots"]-qty)*b["usd"]/b["lots"])


def compare(before,after):
    prev,x,g = before
    curr,y,h = after
    a,b = [{t["minute"]:t for t in rows} for rows in (x,y)]
    u,v = [{t["minute"]:t for t in rows} for rows in (g,h)]
    require(u.keys()==v.keys(),"Unmatched attempts")
    rows = []
    for t in sorted(a.keys()|b.keys()):
        d = dict(entry=0.,exit=0.,direct_cost=0.,quantity=0.,removed=0.,added=0.)
        old,new = a[t]["usd"] if t in a else 0.,b[t]["usd"] if t in b else 0.
        status = "common"
        if t in a and t in b:
            d.update(ticket_delta(a[t],b[t]))
        elif t in a:
            status,d["removed"] = "removed",-old
        else:
            status,d["added"] = "added",new
        require(abs(sum(d.values())-new+old)<1.e-6,"Unreconciled ticket")
        rows.append(dict(code=curr["code"],before=prev["stage"],after=curr["stage"],minute=t,
                         status=status,prior_decision=u[t]["decision"],new_decision=v[t]["decision"],
                         prior_net=round(old,6),new_net=round(new,6),**d))
    total = {k:round(sum(t[k] for t in rows),6)
             for k in ("entry","exit","direct_cost","quantity","removed","added")}
    diff = round(curr["net"]-prev["net"],6)
    require(abs(sum(total.values())-diff)<1.e-5,"Unreconciled transition")
    return dict(code=curr["code"],before=prev["stage"],after=curr["stage"],net_change=diff,
                trade_change=len(y)-len(x),dd_change_pp=round(curr["dd_pct"]-prev["dd_pct"],6),
                shared=len(a.keys()&b.keys()),dropped=len(a.keys()-b.keys()),
                opened=len(b.keys()-a.keys()),**total),rows


def breakdown(ledger):
    rows = []
    for field in ("side","period","side_period","regime","date","reason"):
        groups = defaultdict(list)
        for t in ledger:
            side = "BUY" if t["side"]==1 else "SELL"
            key = dict(side=side,period=t["period"],side_period=f"{side} {t['period']}",
                       regime=t["regime"],date=t["minute"][:10],reason=t["reason"])[field]
            groups[t["code"],t["stage"],key].append(t)
        for (code,stage,value),tr in groups.items():
            rows.append(dict(code=code,stage=stage,field=field,value=value,trades=len(tr),
                             wins=sum(t["usd"]>0 for t in tr),
                             net=round(sum(t["usd"] for t in tr),6)))
    return rows


def main():
    ctx = inputs()
    refs = {(t["code"],t["phase"]):t for t in read("recheck",OLD/"exits")}
    refs.update({(t["code"],t["scenario"]):t for t in read("controls",OLD/"quotes")})
    runs,trades,decisions,summary,matches = [],[],[],[],[]
    for code in MODELS:
        before = None
        for s in STEPS:
            current = simulate(*ctx,code,s)
            row,tr,attempts = current
            if s[0]=="main" or (code=="U04" and s[0]=="instant"):
                ref = refs[code,s[0]]
                require(all(abs(row[k]-float(ref[k]))<1.e-6 for k in
                            ("sessions","trades","buys","sells","net","dd_pct")),"Archived control")
            if before:
                change,tickets = compare(before,current)
                summary.append(change)
                matches.extend(tickets)
            before = current
            runs.append(row)
            trades.extend(tr)
            decisions.extend(attempts)
            print(code,s[0],len(tr),row["net"],row["dd_pct"],flush=True)
    for name,records in (("runs",runs),("changes",summary),("matches",matches),("decisions",decisions),
                        ("trades",trades),("breakdown",breakdown(trades))):
        save(name,records,DOC)


if __name__=="__main__":
    main()
