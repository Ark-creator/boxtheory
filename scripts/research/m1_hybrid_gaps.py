"""Verify the frozen hybrid and both original controls under adverse M1 jumps."""
import csv
from math import floor
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04adaptive as prior
from m1_exposure4_gaps import gap,summarize
from m1_lab import require,stamp


def verify_route(r,m,t):
    """Rebuild the branch of a submitted hybrid order from archived prices."""
    i = int(m["time"].searchsorted(t["opened"]))
    require(i>=75 and t["opened"]-m["time"][i-75]==4500,"Missing M1 prices")
    delta = np.diff(m["close"][i-31:i])
    path = sum(abs(x) for x in delta)
    efficiency = (m["close"][i-1]-m["close"][i-31])/path if path>gap.EPS else 0.
    turns = sum(a*b<0 for a,b in zip(delta,delta[1:]))
    tr = [max(m["high"][j],m["close"][j-1])-min(m["low"][j],m["close"][j-1])
          for j in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    require(t["entry_atr"]==atr and turns==t["turns"] and
            abs(efficiency-t["efficiency"])<gap.EPS and
            atr+gap.EPS>=.49*r.minimum and atr<(2.-gap.EPS)*sum(tr[:60])/60,
            "Entry context mismatch")
    if turns>=10 and abs(efficiency)<=r.cutoff+gap.EPS and atr+gap.EPS>=.49*r.rapid:
        branch = "swing"
    else:
        branch = "trend"
        side = t["side"]
        def confirms(n):
            end = i-t["opened"]//60%n
            return side*(m["close"][end-1]-m["open"][end-n])>0
        require(side*efficiency+gap.EPS>=.20 and (confirms(5) or confirms(15 if side==1 else 30)),
                "Unconfirmed trend direction")
    require(branch==t["branch"] and t["trail_eligible"]==(branch==r.trailing),
            "Wrong branch or trailing eligibility")


def check_stops(book,m):
    tickets = {t["opened"]:t for t in book.ledger}
    allowed = {o for o in tickets if book.wants_trail(o)}
    require(allowed=={o for o,t in tickets.items() if t["trail_eligible"]},"Eligibility mismatch")
    if book.hybrid:
        for t in tickets.values():
            verify_route(book.hybrid,m,t)
    stops = {o:t["original_sl"] for o,t in tickets.items()}
    rule = book.policy_rule
    moved = set()
    log = {(q["opened"],q["moved"]):q for q in book.moves}
    require(len(log)==len(book.moves)==book.trail_updates,"Duplicate or missing trail updates")
    if allowed:
        require(rule.trigger==1.75 and rule.distance==2.,"Unexpected trail policy")
    tighter_minutes = 0
    for minute,at in book.snapshots.items():
        side = at.side
        price = at.bid if side==1 else at.ask
        # A change in price and equity can raise subsequent exposure above six.
        # The order-time limit is checked only immediately after a new fill.
        if minute in tickets and book.limit:
            gross = at.ask*sum(p.lots for p in at.holdings)/tickets[minute]["basis"]
            require(abs(tickets[minute]["gross_at_order"]-gross)<gap.EPS and
                    gross<=6.+gap.EPS,"Aggregate order value")
        for p in at.holdings:
            t = tickets[p.opened]
            require(side==t["side"] and p.entry==t["entry"] and
                    min(side*(price-p.stop),side*(t["tp"]-price))>0,"Open bracket mismatch")
            before = expected = stops[p.opened]
            if (p.opened in allowed and p.opened<minute and
                    side*(price-p.entry)+gap.EPS>=1.75*abs(p.entry-t["original_sl"])):
                i = int(m["time"].searchsorted(minute))
                require(i>=15 and minute-m["time"][i-15]==900,"Missing trailing history")
                atr = round(sum(max(m["high"][j],m["close"][j-1])-
                                min(m["low"][j],m["close"][j-1]) for j in range(i-14,i))/14,8)
                candidate = side*floor((side*price-2*atr)*100+1.e-9)/100
                if (side*(candidate-before)>gap.EPS and
                        side*(candidate-p.entry)+gap.EPS>=at.slip+at.fee and
                        min(side*(price-candidate),side*(t["tp"]-price))>=.20-gap.EPS):
                    expected = candidate
                    q = log.pop((stamp(p.opened),stamp(minute)))
                    require((q["side"],q["old"],q["new"],q["price"],q["atr"])==
                            (side,before,expected,price,atr),"Trailing log differs from quote")
                    moved.add(p.opened)
            require(p.stop==expected,"Unexpected live stop")
            stops[p.opened] = expected
        tighter_minutes += int(any(p.opened in moved for p in at.holdings))
    require(not log and moved<=allowed and all(t["sl"]==stops[o] for o,t in tickets.items()),
            "Unmatched final stops")
    return dict(trail_updates=book.trail_updates,tighter_minutes=tighter_minutes,
                trailing_branch=book.hybrid.trailing if book.hybrid else "all" if allowed else "none",
                eligible_tickets=len(allowed),trailed_tickets=len(moved))


def inspect(study,series,code):
    base,original = study.run(*series,code,gap.EXT_START,gap.EXT_END)

    class Observed(gap.Observe,type(original)):
        pass

    r,b = study.run(*series,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    require(r==base and b.ledger==original.ledger and b.moves==original.moves and
            r["sessions"]==231,"Observer changed executions")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    m = series[0]
    minutes = np.array(list(b.snapshots))
    indices = m["time"].searchsorted(minutes)
    require(np.all(np.diff(minutes)>0) and np.array_equal(m["time"][indices],minutes)
            and np.array_equal(m["open"][indices],[v.bid for v in b.snapshots.values()]),
            "Held minutes or bids differ from archive")
    audit = check_stops(b,m)
    if code.startswith("U04-"):
        require(not b.limit and not audit["eligible_tickets"],"U04 changed")
    else:
        require(b.limit==6.,"Missing cap")
    if code.startswith("V04-"):
        require(audit["eligible_tickets"]==r["trades"],"V04 changed")
    return b.snapshots.values(),r["trades"],audit


def verify_controls(rows):
    old = {(r["code"],float(r["jump_pct"])):r for r in prior.read("gaps/summary")}
    require(len(old)==18,"Missing reference")
    for r in rows:
        if r["code"].startswith(("U04-","V04-")):
            ref = old.pop((r["code"],r["jump_pct"]))
            require(all(r[k]==float(x) for k,x in ref.items() if k!="code"),"Control changed")
    require(not old,"Incomplete controls")


def main():
    import m1_hybrid as study
    folder = study.DOC/"gaps"
    codes = study.panel()
    require(len(set(codes))==len(codes)==9 and
            {c[0]+c[-3:] for c in codes}=={k+p for k in "UVH" for p in prior.TIERS},"Panel changed")
    series = study.prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,checks = inspect(study,series,code)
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
    (folder/"GAPS.md").write_text(report(codes,rows),encoding="utf8")


def report(codes,rows):
    index = {(r["code"],r["jump_pct"]):r for r in rows}
    order = sorted(codes,key=lambda c:(c[-3:],"UVH".index(c[0])))
    hybrids = [index[c,2.] for c in order if c.startswith("H")]
    out = ["# Hybrid | Sudden price gaps","",
           "How much equity could an abrupt adverse price move erase? We applied one jump at a time "
           "to all open positions at every exposed minute open. The table shows the largest immediate "
           "loss as a percentage of equity just before the jump. A result over 100% signals possible "
           "account exhaustion. It does not establish a negative balance or a broker liquidation price.",
           "",
           "| Strategy | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in order:
        a,b,d = (index[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["held_minutes"]:,} | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","Warnings count minutes when stressed equity reached or fell below 20% of held "
            "margin, including nonpositive marks. Consecutive minutes can involve the same trades.",
            "",
            "The 6× limit on V04 and the hybrid applies at order submission. Peak exposure divides "
            "current bid value of the remaining lots by net liquidation equity. Costs and price "
            "changes can lift this ratio above six after submission.",
            "",
            "## Selective trailing stops","",
            "| Hybrid | Total trades | Eligible for trailing | Trades tightened | Stop changes | Minutes with all stops crossed by 2% jump |",
            "|---|---:|---:|---:|---:|---:|"]
    for r in hybrids:
        out.append(f'| {r["code"]} | {r["trades"]} | {r["eligible_tickets"]} | '
                   f'{r["trailed_tickets"]} | {r["trail_updates"]} | '
                   f'{r["crossed_all"]:,} of {r["held_minutes"]:,} |')
    out += ["",f'The hybrid trails only {hybrids[0]["trailing_branch"]} trades. '
            "We rebuilt each branch decision from pre-entry candles and reconstructed each eligible stop at later "
            "minute opens using ATR14 from completed candles. We verified every change against "
            "the trading log. A jump can skip a tightened stop. No fill at the skipped price is assumed.",
            "",
            "## Method and checks","",
            "Each $1,000 account uses the 231 MT5 sessions from February 2 to December 22, 2026. "
            "The observer records the positions after opening fills, exits and stop updates, before "
            "each minute’s high and low. The bid jumps down for buys or up for sells, rounded outward "
            "to cents. The ask remains $0.22 above the bid. We mark every ticket on its executable "
            "side with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. Both "
            "equity marks include costs. Margin uses entry quotes at 1:500.",
            "",
            "Each jump starts from a fresh copy of the historical holdings. These isolated shocks "
            "measure sensitivity. They do not estimate realized drawdown, event probabilities or "
            "broker liquidation outcomes. Larger gaps, wider spreads and delays remain possible.",
            "",
            "All nine accounts matched separate replays with the observer disabled. We checked "
            "open quantities, live stops, margin and bid quotes. The 18 U04 and V04 scenarios "
            "matched the earlier gap results.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_hybrid_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
