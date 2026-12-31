"""Independent U04 cap, bracket and gap checks on the frozen candle panel."""
import csv
from math import floor
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_hybrid
from m1_exposure4_gaps import gap,summarize
from m1_lab import require
from m1_u04adaptive_gaps import stop_audit


def bracket(m,i,plan,at,t):
    side,atr = at.side,plan.atr
    quote = at.ask if side==1 else at.bid
    require(side==plan.side and abs(t["entry"]-quote-side*.1)<gap.EPS,"Bad executable entry")
    hot = m["high"][i-1]-m["low"][i-1]+1.e-9>=1.5*atr
    # Reconstruct the E06 high-range widening, stop rounding and obstacle cap.
    raw = side*plan.stop-(.15*atr if hot else 0.)
    sl = floor(raw*100+1.e-9)/100
    risk = side*quote-sl
    room = risk*(3 if hot else 4)
    if plan.obstacle:
        room = min(room,side*(plan.obstacle-quote)-.05*atr)
    tp = floor(100*(side*quote+room)+1.e-9)/100
    require(t["original_sl"]==side*sl and t["tp"]==side*tp and
            abs(at.bid-m["close"][i-1])<=.25*atr+gap.EPS and
            risk<=3*atr+gap.EPS and .22<=.12*risk+gap.EPS and tp-side*quote+gap.EPS>=risk,
            "Original stop, target or room changed")
    return risk+.27


def positions(book,m,plans,code):
    tickets = {t["opened"]:t for t in book.ledger}
    limited = 0
    for minute,t in tickets.items():
        at = book.snapshots[minute]
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        mark = at.bid if at.side==1 else at.ask
        prior = [p for p in at.holdings if p.opened!=minute]
        equity = at.cash+sum((at.side*(mark-p.entry)-.17)*p.lots for p in prior)
        basis = min(at.cash,equity)
        used = sum(p.lots for p in prior)
        gross = at.ask*(used+t["lots"])/basis
        require(abs(t["basis"]-basis)<gap.EPS and abs(t["gross_at_order"]-gross)<gap.EPS,
                "Reconstructed basis or combined gross differs")
        require(abs(t["planned"]-t["lots"]*unit)<gap.EPS,"Stop budget per ticket")
        total = sum(tickets[p.opened]["planned"] for p in at.holdings)
        daily = 100*((at.cash-total)/t["day_open"]-1)
        require(abs(100*total/basis-t["portfolio_pct"])<gap.EPS and
                total<=basis*book.profile.book/100+gap.EPS and
                abs(daily-t["projected_day_pct"])<gap.EPS and
                daily>=-book.profile.daily-gap.EPS,"Combined or daily budget")
        lots = basis*t["tier"]/100/unit
        require(t["lots"]==min(1000.,floor(lots*100+1.e-10)/100),"Risk rounding")
        limited += check_limit(book,basis,unit,used,at,t,gross,code,m,i)
    factors = [t["factor"] for t in tickets.values()]
    return dict(peak_gross=round(max(t["gross_at_order"] for t in tickets.values()),8),
                cap_reductions=limited,full=factors.count(1.),half=factors.count(.5),
                quarter=factors.count(.25),eighth=factors.count(.125))


def inspect(model,series,code):
    base,plain = model.run(*series,code,gap.EXT_START,gap.EXT_END)

    class Observed(gap.Observe,type(plain)):
        pass

    row,b = model.run(*series,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    require(row==base and b.ledger==plain.ledger and b.moves==plain.moves and
            row["sessions"]==231,"Observer changed executions")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    m,data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "M1 observations differ from archive")
    audit = positions(b,m,data["U04"][1],code)
    audit.update(stops(b,m,code))
    return b.snapshots.values(),len(b.ledger),audit


def verify_controls(rows):
    old = {(r["code"],float(r["jump_pct"])):r for r in m1_hybrid.read("gaps/summary")
           if r["code"].startswith(("U04-","V04-"))}
    require(len(old)==18,"Missing references")
    for r in rows:
        if r["code"].startswith(("U04-","V04-")):
            ref = old.pop((r["code"],r["jump_pct"]))
            require(r["trailing_branch"]==ref["trailing_branch"] and
                    all(r[k]==float(x) for k,x in ref.items() if k not in ("code","trailing_branch")),
                    "U04 or V04 control changed")
    require(not old,"Missing control results")


def stops(book,m,code):
    from types import SimpleNamespace
    if code.startswith("U04-"):
        require(not book.trail,"U04 trailing changed")
    if code.startswith("V04-"):
        require(book.trail,"V04 trailing changed")
    if book.trail:
        require((book.policy_rule.trigger,book.policy_rule.distance) in ((1.25,1.5),(1.75,2.)),
                "Unexpected trail policy")
    # An inactive G policy has no trigger, so explicitly pass no rule to the
    # legacy checker. It will require a fixed stop at every observed minute.
    audit = stop_audit(SimpleNamespace(policy_rule=book.policy_rule if book.trail else None,
                                       snapshots=book.snapshots,ledger=book.ledger,moves=book.moves,
                                       trail_updates=book.trail_updates),m)
    return dict(**audit,trailing_branch="all" if book.trail else "none",
                eligible_tickets=len(book.ledger) if book.trail else 0,
                trailed_tickets=sum(t["sl"]!=t["original_sl"] for t in book.ledger))


def check_limit(book,basis,unit,used,at,t,gross,code,m,i):
    # Rebuild the state immediately before this order. Same-minute high/low
    # exits have not yet happened. The model blocks orders after opening exits.
    cash = peak = 1000.
    streak = 0
    for z in book.ledger:
        if z["closed"]>=at.minute:
            break
        cash += z["usd"]
        peak = max(peak,cash)
        if z["usd"]<0:
            streak += 1
        elif z["usd"]>0:
            streak = 0
    require(abs(cash-at.cash)<gap.EPS and streak==t["streak"] and abs(peak-t["order_peak"])<gap.EPS,
            "Cash, closed peak or loss streak mismatch")
    tr = [max(m["high"][j],m["close"][j-1])-min(m["low"][j],m["close"][j-1])
          for j in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    require(t["entry_atr"]==atr and abs(t["ratio"]-ratio)<gap.EPS,"Relative volatility mismatch")
    raw = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)
    tier = raw*book.profile.ticket/2
    require(tier==t["original_tier"],"Adaptive tier changed")
    if t["period"]==21 and atr+gap.EPS<8*.22:
        tier *= .5
    factor,ceiling = 1.,None
    if code.startswith("G"):
        r = book.policy_rule
        def confirms(n):
            end = i-at.minute//60%n
            return at.side*(m["close"][end-1]-m["open"][end-n])>0
        votes = int(confirms(5))+int(confirms(15 if at.side==1 else 30))
        both = votes==2
        delta = np.diff(m["close"][i-31:i])
        path = sum(abs(x) for x in delta)
        moves = sum(a*b<0 for a,b in zip(delta,delta[1:]))
        reversal = (moves>=10 and abs(sum(delta))<=(.25+gap.EPS)*path and
                    atr+gap.EPS>=3.5*.49)
        require(atr+gap.EPS>=r.minimum*.49 and ratio+gap.EPS<2. and
                (r.mode=="size" or both or votes==1 and
                 (r.mode=="one" or r.mode=="mixed" and reversal)),"Entry filter changed")
        volatile = ratio>1.5+gap.EPS or atr+gap.EPS<1.5*r.minimum*.49
        below = basis<=.96*peak+gap.EPS
        factor = .5**sum(map(int,[not both,volatile,below]))
        ceiling = 4.*factor
        require(book.limit==4. and t["factor"]==factor and t["ceiling"]==ceiling,
                "Incorrect risk or notional reduction")
    elif code.startswith("V04-"):
        require(book.limit==6.,"V04 cap changed")
        factor = .5 if ratio>1.5+gap.EPS or atr+gap.EPS<1.5*2*.49 else 1.
        ceiling = 6.
    else:
        require(book.limit is None,"U04 gained a gross cap")
    risk_lots = tier*factor*basis/100/unit
    available = max(0.,ceiling*basis/at.ask-used) if ceiling else float("inf")
    expected = min(risk_lots,available)
    require(t["lots"]==min(1000.,floor(expected*100+1.e-10)/100) and
            abs(t["tier"]-expected*unit*100/basis)<gap.EPS and
            (ceiling is None or gross<=ceiling+gap.EPS),"Incorrect final quantity or cap")
    return int(available<risk_lots-gap.EPS)


def main():
    import m1_u04shield as model
    folder = model.DOC/"gaps"
    names = ("U04","V04",model.chosen())
    codes = [name+"-"+tier for tier in m1_hybrid.TIERS for name in names]
    require(len(set(codes))==9 and set(codes)==set(model.panel()),"Unexpected panel")
    series = model.prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,checks = inspect(model,series,code)
        previous = None
        for bps in gap.BPS:
            row,details,flags = summarize(code,bps,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            if previous:
                require(all(row[k]>=previous[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Decreasing gap severity")
            rows.append(dict(**row,**checks))
            examples.extend(details)
            incidents.extend(flags)
            previous = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],
              checks,flush=True)
    verify_controls(rows)
    require(len(rows)==27 and len(examples)==81 and incidents,"Incomplete panel")
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=list(items[0]))
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows,names[-1]),encoding="utf8")


def report(codes,rows,name):
    index = {(r["code"],r["jump_pct"]):r for r in rows}
    test = [r for r in rows if r["code"].startswith("G") and r["jump_pct"]==2.]
    passes = sum(x["max_loss_pct"]<=10. for x in test)
    worst = max(test,key=lambda r:r["max_loss_pct"])
    out = ["# U04 protection | Sudden price gaps","",
           f'**{name} met the 10% gap-loss threshold at {passes} of 3 risk settings.** '
           f'The largest simulated loss on {name} from a 2% adverse jump was '
           f'{worst["max_loss_pct"]:.2f}% of equity just before the jump, on {worst["code"]}. '
           'This checks one condition in the research plan. A larger move, wider spread or '
           'execution delay could cause a greater loss.',"",
           "| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (index[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","The gap columns show the largest immediate loss as a share of pre-jump equity. "
            "Losses above 100% indicate possible exhaustion of equity. The model cannot establish "
            "a negative account balance, liquidation price or likelihood of such a move. Warnings "
            "count minutes when stressed equity reached or fell below 20% of held margin, including "
            "nonpositive marks. Consecutive minutes can involve the same trades.",
            "",
            "At submission, exposure divides the ask value of all open lots including the new order "
            "by the smaller of balance and equity. While held, it divides bid value by net liquidation "
            "equity. Costs and subsequent price changes can lift that ratio above the initial limit.",
            "",
            "## Sizing and stop checks","",
            "| Strategy | 4× cap | 2× cap | 1× cap | 0.5× cap | Orders constrained by cap | Trades tightened | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in test:
        require(sum(r[k] for k in ("full","half","quarter","eighth"))==r["trades"],
                "Missing gross limit counts")
        out.append(f'| {r["code"]} | {r["full"]} | {r["half"]} | {r["quarter"]} | {r["eighth"]} | '
                   f'{r["cap_reductions"]} of {r["trades"]} | {r["trailed_tickets"]} | {r["trail_updates"]} |')
    out += ["","The four cap columns count filled orders by the ceiling in effect at submission. "
            "We independently reconstructed order quantities, the original stop and target, "
            "combined and daily commitments and applicable stop changes. For the selected rule we "
            "rebuilt the confirmation, volatility and drawdown reductions. An order counts as "
            "constrained if the gross limit reduced available lots before rounding down to 0.01.",
            "",
            "## Method and limits","",
            "Each $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026. "
            "At every exposed minute open we recorded all positions after opening fills, exits and "
            "any stop updates, before the minute’s high and low. From each snapshot we applied "
            "separate adverse jumps, down for buys and up for sells, rounded outward to cents. "
            "No fill at a skipped stop price is assumed.",
            "",
            "The ask stays $0.22 above the bid. We mark every position on its executable side with "
            "$0.10 adverse movement per fill and a $0.07 round-trip fee per ounce. Both equity marks "
            "include costs. Margin uses entry quotes at 1:500. Each jump starts from a fresh copy "
            "of the historical holdings. This estimates exposure to isolated jumps. It does not "
            "measure realized drawdown or simulate a broker liquidation sequence.",
            "",
            "All nine accounts matched the corresponding standard replay. All 18 U04 and V04 gap "
            "checks matched the earlier hybrid study.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_u04shield_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
