"""Independent attribution of archived W6 vs S06 and P12. No selection or deployment."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_climate import ClimateBook, DOC as PREVIOUS, DAY, ROOT, pace, require
from m1_climate_history import history
from m1_climate_restore import restore
from m1_lab import stamp

DOC = ROOT/"docs/research/m1-robust-mt5-2026-12-27/diagnosis"
CODES = ("S06","P12","W6")
EPS = 1e-5


class Trace(ClimateBook):
    """Record the actual guard on the W6 account, including path-dependent skips."""
    def __init__(self, variant, args, info, cost):
        self.variant = variant
        self.decisions = {}
        super().__init__(variant if variant in ("S06","P12") else "V6",info,*args,cost=cost)
        if variant=="no_partial":
            self.partial = False

    def enter(self, minute, *args):
        reason = super().enter(minute,*args)
        self.decisions[minute] = reason or "filled"
        return reason

    def entry_guard(self, minute, plan, bid, ask):
        reason = super().entry_guard(minute,plan,bid,ask)
        if self.variant=="no_extra_screen" and reason in ("expensive","unstable"):
            return None
        if self.variant=="no_atr_screen" and reason=="expensive":
            # Keep original drift screen and the $0.40 absolute spread ceiling.
            if ask-bid <= .40+1e-8:
                return "unstable" if abs(bid-self.signal_close)>.15*plan.atr+1e-8 else None
        return reason


def pnl(ts):
    return sum(t["usd"] for t in ts)


def brief(ts):
    return dict(trades=len(ts),wins=sum(t["usd"]>0 for t in ts),losses=sum(t["usd"]<0 for t in ts),
                net=round(pnl(ts),6),fees_spread_slip=round(sum(t["friction"] for t in ts),6))


def direct(t):
    # Same actual ticket and final price. No re-sizing or follow-on decisions.
    return t["partial_lots"]*t["side"]*(t["cut_price"]-t["exit"]) if t["cut_at"] else 0.


def replay(m,data,a,z,variant,*,spread=.22,cost=1,omit=()):
    source = variant if variant in ("S06","P12") else "W6"
    args,plans,info = data[source]
    if variant=="no_pullbacks":
        plans = data["V1"][1]
        require(plans=={i:p for i,p in data["W6"][1].items()
                        if info[int(m["time"][i])].kind=="original"},"Unexpected retained entry")
    if variant=="allow_extreme":
        # Retain W6 sizing, including half the normal risk on extreme signals.
        plans = plans | data["S06"][1]
    if omit:
        plans = {i:p for i,p in plans.items() if m["time"][i]//DAY not in omit}
    b = Trace(variant,args,info,cost)
    r = pace.s.replay(b,m,plans,a,z,spread=spread)
    ts = b.ledger
    require(not b.active and len(b.decisions)==len(plans) and
            r["closed"]==len(ts)==len({t["opened"] for t in ts}) and
            abs(pnl(ts)-r["net_usd"])<EPS and all(
            b.decisions[t["opened"]]=="filled" and t["tier"]<=2 and
            t["portfolio_pct"]<=3+EPS and t["projected_day_pct"]>=-3-EPS and
            abs(t["usd"]-direct(t)-t["lots"]*(t["side"]*(t["exit"]-t["entry"])-b.fee))<EPS and
            abs(t["friction"]-t["lots"]*(spread+2*b.slip+b.fee))<EPS for t in ts),
            "Account or costs mismatch")
    return b,r


def overview(b,r):
    ts = b.ledger
    cuts = [direct(t) for t in ts if t["cut_at"]]
    costs = [t["friction"] for t in ts]
    atr = [b.info[t["opened"]].atr for t in ts]
    return dict(sessions=r["days"],**brief(ts),dd_pct=r["equity_drawdown_pct"],
                min_cost=round(min(costs),6),median_cost=round(median(costs),6),
                median_atr=round(median(atr),6),atr_below_gate=sum(.18*x+1e-8<r["spread"] for x in atr),
                spread_skips=b.skips["expensive"],drift_skips=b.skips["unstable"],
                partials=len(cuts),helped=sum(x>0 for x in cuts),hurt=sum(x<0 for x in cuts),
                direct_partial=round(sum(cuts),6))


def compare(year,code,old,new):
    def by_key(b):
        return {(t["opened"],t["side"]):t for t in b.ledger}
    x,y = by_key(old),by_key(new)
    shared = x.keys() & y.keys()
    missing = [x[k] for k in x if k not in shared]
    added = [y[k] for k in y if k not in shared]
    require(all(all(x[k][col]==y[k][col] for col in ("entry","original_sl","tp","exit","closed"))
                for k in shared),"Unmatched trade economics")
    matched = [y[k] for k in sorted(shared)]
    left = [x[k] for k in sorted(shared)]
    delta = pnl(matched)-pnl(left)
    resizing = sum((q["lots"]-p["lots"])*p["usd"]/p["lots"] for p,q in zip(left,matched))
    require(abs(delta-resizing-sum(map(direct,matched)))<EPS,"Attribution mismatch")
    require(abs(delta+pnl(added)-pnl(missing)-(new.balance-old.balance))<EPS,"Decomposition")
    groups = {"matched_reference":left,"matched_W6":matched,"missing":missing,"added":added}
    for t in missing:
        reason = new.decisions.get(t["opened"],"extreme")
        require(reason!="filled" and (reason!="extreme" or t["regime"]=="extreme"),"Missing cause")
        groups.setdefault("missing_"+reason,[]).append(t)
    for t in added:
        groups.setdefault("added_"+t["kind"],[]).append(t)
    rows = []
    for group,ts in groups.items():
        wins = sorted([t["usd"] for t in ts if t["usd"]>0],reverse=True)
        rows.append(dict(year=year,reference=code,group=group,**brief(ts),
                         best_win=round(max(wins,default=0),6),
                         best_three_wins=round(sum(wins[:3]),6),
                         median_atr=round(median(new.info[t["opened"]].atr for t in ts),6) if ts else None,
                         direct_partial=round(sum(map(direct,ts)),6),
                         size_delta=round(resizing,6) if group=="matched_W6" else None))
    return rows


def main():
    ref = {(r["phase"],r["code"]):r for name in ("candles","restored")
           for r in pace.read(name,PREVIOUS) if r["code"] in CODES}
    totals,mix,matches,days = [],[],[],[]
    for phase,(m,data),a,z,opts in history():
        if phase not in ("older","base"):
            continue
        year = 2025 if phase=="older" else 2026
        data["W6"] = restore(m,data)["V6"]
        books = {}
        for code in (*CODES,"no_pullbacks","no_partial","no_extra_screen","no_atr_screen","allow_extreme"):
            b,r = replay(m,data,a,z,code)
            row = dict(year=year,code=code,**overview(b,r))
            totals.append(row)
            if code not in CODES:
                continue
            prior = ref[phase,code]
            require(all(abs(row[k]-float(prior[k]))<EPS for k in ("sessions","trades","net","dd_pct","partials")),
                    "Original W6 or control changed")
            books[code] = b
            for col in ("side","kind","regime"):
                for val in sorted({t[col] for t in b.ledger}):
                    ts = [t for t in b.ledger if t[col]==val]
                    mix.append(dict(year=year,code=code,field=col,value=val,**brief(ts)))
            daily = Counter()
            for t in b.ledger:
                daily[t["closed"]//DAY] += t["usd"]
            ranked = daily.most_common(3)
            for n in (1,3):
                omit = [d for d,v in ranked[:n]]
                _,out = replay(m,data,a,z,code,omit=omit)
                days.append(dict(year=year,code=code,top_days=n,dates=" ".join(stamp(d*DAY)[:10] for d in omit),
                                 recorded_profit=round(sum(daily[d] for d in omit),6),
                                 replay_without_days=out["net_usd"]))
            h,extra = replay(m,data,a,z,code,spread=.32,cost=2)
            totals.append(dict(year=year,code=code+"_stress",**overview(h,extra)))
        for code in CODES[:2]:
            matches.extend(compare(year,code,books[code],books["W6"]))
        for rec in days:
            if rec["year"]==year:
                rec["W6_on_dates"] = round(pnl(t for t in books["W6"].ledger
                                               if stamp(t["opened"])[:10] in rec["dates"].split()),6)
        print("Checked", year,flush=True)
    for file,rows in (("portfolios",totals),("mix",mix),("matched",matches),("concentration",days)):
        pace.save(file,rows,DOC)


if __name__=="__main__":
    main()
