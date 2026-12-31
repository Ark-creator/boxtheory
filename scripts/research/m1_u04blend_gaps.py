"""Independent order checks and adverse jumps on the frozen U04 blend. Offline only."""
import csv
from math import floor
from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04shield as prior
from m1_u04shield_gaps import bracket
from m1_hybrid_gaps import check_stops
from m1_exposure4_gaps import gap,summarize
from m1_lab import require

EPS = gap.EPS


def inspect(model,series,reference,code):
    # Compare each observed control with its original model, including the
    # old G15D4 diagnostic that was absent from the historical gap report.
    if code.endswith("D1-P35"):
        baseline,plain = prior.run(*reference,"G15D1-P35",gap.EXT_START,gap.EXT_END)
    elif code.startswith("J"):
        baseline,plain = model.run(*series,code,gap.EXT_START,gap.EXT_END)
    else:
        baseline,plain = prior.run(*reference,code,gap.EXT_START,gap.EXT_END)

    class Observed(gap.Observe,model.Book):
        pass

    r,b = model.run(*series,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    require(r["sessions"]==231 and b.moves==plain.moves and len(b.ledger)==len(plain.ledger) and
            all(r[k]==baseline[k] for k in ("trades","net","dd_pct","peak_gross","peak_book","peak_flat")),
            "Replay results changed")
    for t,v in zip(b.ledger,plain.ledger):
        require(all(t[k]==value for k,value in v.items()),"Control fills changed")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    m,data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    audit = orders(b,m,data["U04"][1],code)
    return b.snapshots.values(),len(b.ledger),audit


def controls(rows):
    old = {(r["code"],float(r["jump_pct"])):r for r in prior.read("gaps/summary")
           if r["code"].startswith(("U04-","G15-"))}
    require(len(old)==18,"Missing U04 or G15 reference")
    for r in rows:
        if r["code"].startswith(("U04-","G15-")):
            ref = old.pop((r["code"],r["jump_pct"]))
            require(r["trailing_branch"]==ref["trailing_branch"] and
                    all(r[k]==float(x) for k,x in ref.items() if k not in ("code","trailing_branch")),
                    "Control gap results changed")
    require(not old,"Missing control checks")


def main():
    import m1_u04blend as model
    out = model.DOC/"gaps"
    names = ("U04","G15","G15D4",model.chosen())
    codes = [c+"-"+tier for tier in prior.TIERS for c in names]
    require(len(set(codes))==12 and set(codes)==set(model.panel()),"Panel changed")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    reference = prior.prepare(study)
    series = model.prepare(study)
    rows,examples,incidents,cap,extra = [],[],[],[],[]
    diagnostic = names[-1]+"D1-P35"
    for code in [*codes,diagnostic]:
        views,trades,checks = inspect(model,series,reference,code)
        previous = None
        for bps in gap.BPS:
            row,details,flags = summarize(code,bps,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            if previous:
                require(all(row[k]>=previous[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Decreasing gap severity")
            target = cap if code==diagnostic else rows
            target.append(dict(**row,**checks))
            (extra if code==diagnostic else examples).extend(details)
            incidents.extend(flags)
            previous = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],
              checks,flush=True)
    controls(rows)
    require(len(rows)==36 and len(examples)==108 and incidents and len(cap)==3,"Incomplete panel")
    out.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents),
                       ("cap",cap),("cap-extremes",extra)):
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=list(items[0]))
            writer.writeheader()
            writer.writerows(items)
    (out/"GAPS.md").write_text(report(codes,rows,names[-1],cap),encoding="utf8")


def decision(book,m,i,at,t,name,basis,peak):
    """Use only candles closed before the M1 submission and the pre-order account."""
    require(i>=75 and m["time"][i]-m["time"][i-75]==4500,"Insufficient history")
    side = at.side
    tr = [max(m["high"][j],m["close"][j-1])-min(m["low"][j],m["close"][j-1])
          for j in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    require(t["entry_atr"]==atr and abs(t["ratio"]-ratio)<EPS,"Volatility mismatch")
    if name.endswith("D1"):
        require(t["branch"]=="cap","Unexpected diagnostic decision")
        return 1.,False
    if name=="U04":
        return 1.,False
    require(atr+EPS>=2*.49 and ratio+EPS<2.,"Volatility gate")
    def agrees(n):
        end = i-at.minute//60%n
        return side*(m["close"][end-1]-m["open"][end-n])>0
    votes = int(agrees(5))+int(agrees(15 if side==1 else 30))
    weak = votes<2
    noisy = ratio>1.5+EPS or atr+EPS<3*.49
    trail = True
    if name=="G15":
        require(votes==2,"G15 missing confirmations")
    elif name.startswith("J"):
        r = book.protection
        def signed(a,z):
            # Close-to-close path with both endpoints included.
            path = sum(abs(m["close"][k]-m["close"][k-1]) for k in range(a+1,z+1))
            return side*(m["close"][z]-m["close"][a])/path if path>EPS else 0.
        pulse = signed(i-11,i-1)
        before = signed(i-31,i-11)
        net = signed(i-31,i-1)
        moves = np.diff(m["close"][i-31:i])
        flips = sum(a*b<0 for a,b in zip(moves,moves[1:]))
        require(flips==t["turns"] and abs(t["fast"]-side*pulse)<EPS and
                abs(t["earlier"]-side*before)<EPS and abs(t["efficiency"]-side*net)<EPS
                and t["last_tr"]==tr[-1],"Closed price context mismatch")
        if ratio>1.5+EPS or tr[-1]+EPS>=2.4*atr:
            branch,minimum = "shock",2
        elif net+EPS>=r.cut and pulse>EPS:
            branch,minimum = "drive",r.votes
        elif (atr+EPS>=r.swing*.49 and
              ((before<=-.20+EPS and pulse+EPS>=.20) or (flips>=10 and abs(net)<=.20+EPS))):
            branch,minimum = "swing",0
        else:
            branch,minimum = "mixed",r.mixed
        require(t["branch"]==branch and votes>=minimum,"Wrong branch or rejected fill")
        noisy = branch=="shock" or atr+EPS<3*.49
        weak = votes<2 and branch in ("swing","mixed")
        trail = branch!="drive"
    else:
        require(name=="G15D4","Unknown control")
    return .5**sum(map(int,[weak,noisy,basis<=.96*peak+EPS])),trail


def orders(book,m,plans,code):
    name = code.split("-")[0]
    tickets = {t["opened"]:t for t in book.ledger}
    allowed = set()
    limited = 0
    # Settle earlier minutes only. An opening exit would preclude a new trade
    # that minute. Intrabar exits on this candle have not happened at entry.
    cash = peak = day_open = 1000.
    streak = cursor = 0
    for minute,t in sorted(tickets.items()):
        at = book.snapshots[minute]
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        while cursor<len(book.ledger) and book.ledger[cursor]["closed"]<minute:
            pnl = book.ledger[cursor]["usd"]
            cash += pnl
            peak = max(peak,cash)
            if pnl!=0:
                streak = streak+1 if pnl<0 else 0
            cursor += 1
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor]
                              if p["closed"]//86400<minute//86400)
        require(abs(at.cash-cash)<EPS and abs(peak-t["order_peak"])<EPS and
                abs(day_open-t["day_open"])<EPS and t["streak"]==streak,"Cash or streak mismatch")
        mark = at.bid if at.side==1 else at.ask
        prior_lots = [p for p in at.holdings if p.opened!=minute]
        equity = cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in prior_lots)
        basis = min(cash,equity)
        factor,trail = decision(book,m,i,at,t,name,basis,peak)
        if trail:
            allowed.add(minute)
        require(abs(basis-t["basis"])<EPS and t["factor"]==factor and
                trail==book.wants_trail(minute)==t["trail_eligible"],"Basis, scaling or trailing")
        tier = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)*book.profile.ticket/2
        require(tier==t["original_tier"],"Order tier changed")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        risk_lots = basis*tier*factor/100/unit
        used = sum(p.lots for p in prior_lots)
        ceiling = None if name=="U04" else 4.*factor
        gross = at.ask*(used+t["lots"])/basis
        require(t["ceiling"]==ceiling and abs(gross-t["gross_at_order"])<EPS
                and (ceiling is None or gross<=ceiling+EPS),"Incorrect aggregate order limit")
        free = max(0.,ceiling*basis/at.ask-used) if ceiling else float("inf")
        expected = min(risk_lots,free)
        require(t["lots"]==min(1000.,floor(100*expected+1.e-10)/100)
                and abs(t["tier"]-100*expected*unit/basis)<EPS and
                abs(t["planned"]-t["lots"]*unit)<EPS,"Incorrect lot size or gross reduction")
        limited += int(free<risk_lots-EPS)
        total = sum(tickets[p.opened]["planned"] for p in at.holdings)
        daily = 100*((cash-total)/day_open-1)
        require(abs(100*total/basis-t["portfolio_pct"])<EPS and
                total<=basis*book.profile.book/100+EPS and
                abs(daily-t["projected_day_pct"])<EPS and
                daily>=-book.profile.daily-EPS,"Combined or daily budget")
    # The hybrid observer verifies the common 1.75R / 2 ATR trail. Supply our
    # independently reconstructed eligibility instead of any reported label.
    proxy = SimpleNamespace(ledger=[dict(t,trail_eligible=t["opened"] in allowed) for t in book.ledger],
                            hybrid=None,policy_rule=book.policy_rule,moves=book.moves,
                            wants_trail=book.wants_trail,limit=book.limit,snapshots=book.snapshots,
                            trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    if name.startswith("J") and not name.endswith("D1"):
        audit["trailing_branch"] = "except drive"
    factors = [t["factor"] for t in tickets.values()]
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in tickets.values()),8),
                cap_reductions=limited,full=factors.count(1.),half=factors.count(.5),
                quarter=factors.count(.25),eighth=factors.count(.125))


def report(codes,rows,name,cap):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    test = [r for r in rows if r["code"].startswith("J") and r["jump_pct"]==2.]
    worst = max(test,key=lambda r:r["max_loss_pct"])
    passes = sum(t["max_loss_pct"]<=10. for t in test)
    out = ["# U04 adaptive comparison | Sudden price gaps","",
           f'**{name} met the 10% gap-loss threshold at {passes} of 3 risk settings.** '
           f'Its worst loss from a hypothetical 2% adverse price jump was '
           f'{worst["max_loss_pct"]:.2f}% of pre-jump equity on {worst["code"]}. '
           'This measures one of the study criteria. Larger jumps, execution delays and wider spreads '
           'could cause larger losses.',"",
           "| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["",f'At the 3.5% trade setting, U04 with only the 4× exposure cap '
            f'({cap[0]["code"]}) lost up to {cap[0]["max_loss_pct"]:.2f}%, '
            f'{cap[1]["max_loss_pct"]:.2f}% and {cap[2]["max_loss_pct"]:.2f}% '
            'under 0.5%, 1% and 2% jumps. This [separate diagnostic](cap.csv) matched the '
            'earlier replay with the same cap. See its [worst observations](cap-extremes.csv).',
            "",
            "The gap columns show the largest immediate loss divided by equity just before a jump. "
            "Values above 100% signal possible account exhaustion. The model cannot establish a negative "
            "balance or liquidation price. Warnings count minutes when stressed equity reaches or falls "
            "below 20% of held margin, including nonpositive marks. Consecutive minutes can involve "
            "the same positions.",
            "",
            "The order multiple divides the total ask value of all open lots, including the new order, "
            "by the smaller of balance and equity. The held multiple divides their current bid value by "
            "net liquidation equity. Costs and price changes can raise exposure after entry.",
            "",
            "## Checks on the selected strategy","",
            "| Strategy | Orders constrained by cap | Eligible for trailing | Trades tightened | Stop changes | Minutes with every stop crossed by 2% jump |",
            "|---|---:|---:|---:|---:|---:|"]
    for r in test:
        out.append(f'| {r["code"]} | {r["cap_reductions"]} of {r["trades"]} | '
                   f'{r["eligible_tickets"]} | {r["trailed_tickets"]} | {r["trail_updates"]} | '
                   f'{r["crossed_all"]:,} of {r["held_minutes"]:,} |')
    out += ["","We reconstructed the decision for each filled order from completed bars and the "
            "account at submission. We checked confirmations, volatility, the closed balance peak, "
            "order sizing, original stops and targets, combined and daily budgets, and stop updates. "
            "An order counts as constrained when the gross limit reduces its risk-based quantity "
            "before rounding down to 0.01 lots. Drive trades kept their original stops.",
            "",
            "## Method and limits","",
            "Every $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026. "
            "We captured positions after opening fills, exits and any stop updates, before the minute’s "
            "high and low. Each independent jump moves the bid down for buys or up for sells, rounded "
            "outward to cents. The ask remains $0.22 higher. No fill at a skipped stop price is assumed.",
            "",
            "All positions are marked at their executable side. Both equity marks incorporate $0.10 "
            "adverse movement per fill and a $0.07 round-trip fee per ounce. Margin uses entry quotes "
            "at 1:500. Each shock starts from a fresh copy of the holdings. The loss figures measure "
            "exposure only. They do not estimate event probabilities, realized drawdown or broker "
            "liquidation outcomes.",
            "",
            "Control executions matched separate replays in the earlier engine. All 18 U04 and G15 "
            "gap summaries matched the prior results. Replaying the selected strategy without the "
            "observer reproduced its ledger at all three settings.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_u04blend_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
