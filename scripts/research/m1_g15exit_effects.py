"""Account for the net changes, holding old size fixed when measuring exit changes."""
from pathlib import Path
from collections import defaultdict
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_g15exit import read, save, require, PROTECTED

PAIRS = (("GJ4","G15D4"),("GJ48","G48"),("G48","G15D4"),("GJ48","GJ4"),("GJ48","G15D4"))


def group(t):
    return (t["phase"],t["cost"]) if "phase" in t else ("quotes","base" if t["scenario"]=="main" else "stress")


def key(t):
    return tuple(t[k] for k in ("opened","side","kind","entry_ms","entry","original_sl","tp"))


def decompose():
    ledgers,totals = defaultdict(dict),{}
    for t in read("history")+read("quotes/fixed"):
        totals[group(t),t["code"].split("-")[0]] = float(t["net"])
    for t in read("trades")+read("quotes/trades"):
        model = t["code"].split("-")[0]
        if model in PROTECTED:
            book = ledgers[group(t),model]
            require(key(t) not in book,"Duplicate ticket")
            book[key(t)] = t
    out,changes = [],[]
    for sample in sorted({k for k,m in ledgers}):
        for new,old in PAIRS:
            tag = dict(phase=sample[0],cost=sample[1],model=new,against=old)
            a,b = [ledgers[sample,m]for m in (new,old)]
            net = totals[sample,new]-totals[sample,old]
            shared = sorted(a.keys()&b.keys())
            gain,size,other,drive = [],[],[],[]
            for idx in shared:
                r,p = a[idx],b[idx]
                require(r["branch"]==p["branch"],"Classification changed on identical entry")
                lots,prev = float(r["lots"]),float(p["lots"])
                per_lot = float(r["usd"])/lots
                change = (per_lot-float(p["usd"])/prev)*prev
                size.append((lots-prev)*per_lot)
                if any(r[k]!=p[k] for k in ("closed","exit","reason")):
                    gain.append(change)
                    (drive if r["branch"]=="drive" else other).append(change)
                    changes.append(dict(**tag,opened=r["opened"],side=r["side"],kind=r["kind"],branch=r["branch"],
                        entry=r["entry"],closed=r["closed"],old_closed=p["closed"],exit=r["exit"],old_exit=p["exit"],
                        reason=r["reason"],old_reason=p["reason"],lots=lots,old_lots=prev,change_at_old_size=round(change,8)))
                else:
                    require(abs(change)<1e-6,"Net change with identical fill prices")
            added = sum(float(a[k]["usd"])for k in a.keys()-b.keys())
            removed = sum(float(b[k]["usd"])for k in b.keys()-a.keys())
            require(abs(net-sum(gain)-sum(size)-added+removed)<1e-5,"Net attribution mismatch")
            out.append(dict(**tag,delta=round(net,6),shared=len(shared),changed_exits=len(gain),
                improved=sum(x>1e-7 for x in gain),worse=sum(x< -1e-7 for x in gain),
                drive_changes=len(drive),drive_delta=round(sum(drive),8),other_delta=round(sum(other),8),
                exit_delta=round(sum(gain),8),size_delta=round(sum(size),8),new_orders=len(a)-len(shared),
                old_only=len(b)-len(shared),added_net=round(added,8),removed_net=round(removed,8),
                unmatched_delta=round(added-removed,8),best_exit_delta=round(max(gain,default=0),8),
                worst_exit_delta=round(min(gain,default=0),8)))
    require(len(out)==50,"Missing pair")
    for t in read("quotes/matched"):
        if t["scenario"] not in ("main","stress"):
            continue
        model,against = [t[k].split("-")[0]for k in ("code","parent")]
        if (model,against) in PAIRS:
            u, = [r for r in out if (r["phase"],r["cost"],r["model"],r["against"])==(*group(t),model,against)]
            for k in ("shared","changed_exits","delta","exit_delta","size_delta","unmatched_delta"):
                require(abs(float(t[k])-u[k])<1e-6,"Quote effect mismatch")
    save("effects",out)
    save("changed-trades",changes)
    print(len(out),"reconciled pairs,",len(changes),"exit changes")


if __name__=="__main__":
    decompose()
