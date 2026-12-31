"""Audit J17-P35 or J18-P35 separately. Frozen blend results stay unchanged."""
import csv
from math import floor
from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04blend as model
from m1_u04blend_gaps import EPS,bracket,check_stops,gap,require,summarize

EXITS = "--exits" in sys.argv
CODE = "J18-P35" if EXITS else "J17-P35"


def decide(m,i,t,basis,peak):
    """Rebuild the submission context using only preceding closes and true ranges."""
    s = t["side"]
    require(i>=75 and m["time"][i]-m["time"][i-75]==4500,"Missing prices")
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    require(atr==t["entry_atr"] and abs(ratio-t["ratio"])<=EPS,"Closed ATR mismatch")
    def confirms(n):
        z = i-int(m["time"][i])//60%n
        return s*(m["close"][z-1]-m["open"][z-n])>0
    both = confirms(5) and confirms(15 if s==1 else 30)
    def efficiency(a,z):
        path = sum(abs(m["close"][j]-m["close"][j-1]) for j in range(a+1,z+1))
        return s*(m["close"][z]-m["close"][a])/path if path>EPS else 0.
    net = efficiency(i-31,i-1)
    pulse = efficiency(i-11,i-1)
    before = efficiency(i-31,i-11)
    moves = np.diff(m["close"][i-31:i])
    turns = sum(a*b<0 for a,b in zip(moves,moves[1:]))
    if ratio>1.5+EPS or tr[-1]+EPS>=2.4*atr:
        label = "shock"
    elif net+EPS>=.25 and pulse>EPS:
        label = "drive"
    elif (atr+EPS>=3.5*.49 and ((before<=-.20+EPS and pulse+EPS>=.20)
                               or (turns>=10 and abs(net)<=.20+EPS))):
        label = "swing"
    else:
        label = "mixed"
    require(t["branch"]==label,"Unexpected follow-up branch")
    if EXITS:
        return 1.,label!="drive"
    # The first two reductions are alternatives. Only the account reduction stacks.
    if label=="shock" or atr+EPS<2*.49 or (label=="swing" and not both):
        factor = .5
    elif (label=="mixed" and not both) or atr+EPS<3*.49:
        factor = .75
    else:
        factor = 1.
    if basis<=.96*peak+EPS:
        factor *= .5
    return factor,label in ("swing","shock")


def verify(book,m,plans):
    require(book.limit==4 and book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected profile")
    require(not any(book.skips[k] for k in ("condition","atr_cost","confirmation")),
            "Extra rejection found")
    cash = peak = 1000.
    cursor = streak = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    for minute,t in sorted(by_open.items()):
        while cursor<len(book.ledger) and book.ledger[cursor]["closed"]<minute:
            pnl = book.ledger[cursor]["usd"]
            cash += pnl
            peak = max(cash,peak)
            if pnl:
                streak = streak+1 if pnl<0 else 0
            cursor += 1
        at = book.snapshots[minute]
        prior = [p for p in at.holdings if p.opened!=minute]
        mark = at.bid if at.side==1 else at.ask
        basis = min(cash,cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in prior))
        require(abs(cash-at.cash)<EPS and abs(t["order_peak"]-peak)<EPS and
                abs(t["basis"]-basis)<EPS and t["streak"]==streak,"Account mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        factor,trail = decide(m,i,t,basis,peak)
        require(t["factor"]==factor and t["ceiling"]==4*factor and
                trail==book.wants_trail(minute)==t["trail_eligible"],"Wrong exposure or trail")
        if trail:
            allowed.add(minute)
        tier = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)*1.75
        require(tier==t["original_tier"],"Unscaled U04 tier")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        used = sum(p.lots for p in prior)
        free = max(0.,4*factor*basis/at.ask-used)
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and gross<=4*factor+EPS
                and abs(unit*t["lots"]-t["planned"])<EPS,"Gross or ticket limit")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*t["day_open"]-EPS,"Book/day limit")
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=book.limit,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    audit["trailing_branch"] = "swing, shock and mixed" if EXITS else "swing and shock"
    factors = [t["factor"] for t in book.ledger]
    require(set(factors)<={1.,.75,.50,.375,.25},"Unexpected factor")
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,full=factors.count(1.),three_quarters=factors.count(.75),
                half=factors.count(.50),three_eighths=factors.count(.375),quarter=factors.count(.25))


def main():
    class Observed(gap.Observe,model.Book):
        pass

    m,data = model.prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    inputs = (m,data,CODE,gap.EXT_START,gap.EXT_END)
    base,plain = model.run(*inputs)
    r,b = model.run(*inputs,book_type=Observed)
    require(r==base and r["sessions"]==231 and b.ledger==plain.ledger and
            b.moves==plain.moves,"Observer changed replay")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    audit = verify(b,m,data["U04"][1])
    rows = []
    for bps in (50,100,200):
        row,_,flags = summarize(CODE,bps,b.snapshots.values(),len(b.ledger))
        require(len(flags)==row["margin_warning"] and
                (not rows or row["max_loss_pct"]>=rows[-1]["max_loss_pct"]),"Jump discrepancy")
        rows.append(dict(**row,**audit))
    out = model.DOC/"gaps"
    out.mkdir(parents=True,exist_ok=True)
    with (out/("exits.csv" if EXITS else "followup.csv")).open("w",encoding="utf8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(CODE,r["net"],r["dd_pct"],[x["max_loss_pct"] for x in rows],rows[-1])


if __name__=="__main__":
    main()
