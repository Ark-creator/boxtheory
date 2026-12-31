"""Offline J18 follow-on audit. Reconcile the earlier controls and stress every held open."""
from math import floor
from pathlib import Path
from types import SimpleNamespace
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04blend as previous
import m1_u04blend_gaps as old
from m1_u04blend_followup_gaps import decide as verify_j18_branch
from m1_u04blend_gaps import EPS,bracket,check_stops,gap,require,summarize

CONTROLS = {"J12D1-P35":"cap","G15D4-P35":"summary","J18-P35":"exits"}


def verify_controls(rows):
    refs = {(code,float(r["jump_pct"])):r for code,source in CONTROLS.items()
            for r in previous.read("gaps/"+source) if r["code"]==code}
    require(len(refs)==9,"Missing gap references")
    for r in rows:
        if r["code"] in CONTROLS:
            ref = refs.pop((r["code"],r["jump_pct"]))
            for k,v in ref.items():
                require(r[k]==(v if k in ("code","trailing_branch") else float(v)),
                        f'Changed gap result {r["code"]} {k}')
    require(not refs,"Missing control checks")


def inspect(model,series,reference,code):
    if code in CONTROLS:
        base,plain = previous.run(*reference,code,gap.EXT_START,gap.EXT_END)
    else:
        base,plain = model.run(*series,code,gap.EXT_START,gap.EXT_END)

    attempts = {}
    class Observed(gap.Observe,model.Book):
        def entry_guard(self,minute,plan,bid,ask):
            result = super().entry_guard(minute,plan,bid,ask)
            if self.guard is not None:
                m = series[0]
                i = int(m["time"].searchsorted(minute))
                _,_,_,votes,atr = context(m,i,plan.side)
                reason = None
                if atr+EPS<1.5*.49:
                    reason = "atr_cost"
                elif votes>=2 and self.guard.conflict=="skip":
                    reason = "confirmation"
                require(minute not in attempts and
                        (result if result in ("atr_cost","confirmation") else None)==reason,
                        "Entry filter decision differs from closed bars")
                attempts[minute] = reason
            return result

    r,b = model.run(*series,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    require(r["sessions"]==231 and b.moves==plain.moves and len(b.ledger)==len(plain.ledger)
            and all(r[k]==base[k] for k in ("trades","net","dd_pct","peak_gross","peak_book","peak_flat")),
            "Replay results changed")
    for t,v in zip(b.ledger,plain.ledger):
        require(all(t[k]==value for k,value in v.items()),"Replay ledger changed")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    m,data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    require(b.limit==4 and b.profile.ticket==3.5 and b.profile.book==b.profile.daily==4,
            "Unexpected order limits")
    plans = data["U04"][1]
    if code in ("J12D1-P35","G15D4-P35"):
        audit = old.orders(b,m,plans,code)
    else:
        audit = audit_orders(b,m,plans,code)
    if code not in CONTROLS:
        require(set(attempts)=={int(m["time"][i]) for i in plans},"Missing order proposals")
        audit.update(proposals=len(attempts),atr_rejects=list(attempts.values()).count("atr_cost"),
                     conflict_rejects=list(attempts.values()).count("confirmation"))
    return b.snapshots.values(),len(b.ledger),audit


def main():
    import m1_j18guard as model
    folder = model.DOC/"gaps"
    selected = model.chosen()+"-P35"
    codes = (*CONTROLS,selected)
    require(set(codes)==set(model.panel()) and len(set(codes))==4,"Unexpected comparison")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    ref,series = previous.prepare(study),model.prepare(study)
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,audit = inspect(model,series,ref,code)
        prev = None
        for q in gap.BPS:
            row,details,flags = summarize(code,q,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect warning count")
            require(not prev or all(row[k]>=prev[k] for k in
                    ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                    "Non-monotonic stress severity")
            rows.append(dict(**row,**audit))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],
              audit,flush=True)
    verify_controls(rows)
    require(len(rows)==12 and len(examples)==36,"Missing tests")
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(dict.fromkeys(k for item in items for k in item)) if items else [
            k for k in examples[0] if k!="measure"]
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows,selected),encoding="utf8")


def context(m,i,s):
    """Regenerate the 10/20-minute signs, closed M5 and ATR before a decision."""
    require(i>=31 and m["time"][i]-m["time"][i-31]==31*60,"Missing closed candles")
    end = i-int(m["time"][i])//60%5
    m5 = np.sign(m["close"][end-1]-m["open"][end-5])
    def efficiency(a,z):
        path = sum(abs(m["close"][j]-m["close"][j-1]) for j in range(a+1,z+1))
        return (m["close"][z]-m["close"][a])/path if path>EPS else 0.
    fast = efficiency(i-11,i-1)
    early = efficiency(i-31,i-11)
    votes = sum((s*fast<=-.20+EPS,s*early<=-.20+EPS,m5==-s))
    atr = round(sum(max(m["high"][j],m["close"][j-1])-min(m["low"][j],m["close"][j-1])
                    for j in range(i-14,i))/14,8)
    return fast,early,m5,votes,atr


def audit_orders(book,m,plans,code):
    import m1_j18guard as model
    rule = None if code=="J18-P35" else model.RULES[code.split("-")[0]]
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    opposed = quiet = braked = 0
    for minute,t in sorted(by_open.items()):
        # Earlier exits have settled. Entries after exits at the same open are blocked.
        while cursor<len(book.ledger) and book.ledger[cursor]["closed"]<minute:
            pnl = book.ledger[cursor]["usd"]
            cash += pnl
            peak = max(cash,peak)
            if pnl:
                streak = streak+1 if pnl<0 else 0
            cursor += 1
        at = book.snapshots[minute]
        positions = [p for p in at.holdings if p.opened!=minute]
        mark = at.bid if at.side==1 else at.ask
        basis = min(cash,cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in positions))
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor] if p["closed"]//86400<minute//86400)
        require(abs(cash-at.cash)<EPS and abs(t["order_peak"]-peak)<EPS and
                abs(t["basis"]-basis)<EPS and abs(day_open-t["day_open"])<EPS
                and t["streak"]==streak,"Historical account state mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        # Validate the J18 label only. Sizing and trailing are verified separately.
        verify_j18_branch(m,i,t,basis,peak)
        fast,early,m5,votes,atr = context(m,i,at.side)
        require(abs(fast-t["fast"])<EPS and abs(early-t["earlier"])<EPS and
                m5==t["m5"] and atr==t["entry_atr"],"Decision input drift")
        factor = 1.
        if rule:
            cost = at.ask-at.bid+2*at.slip+at.fee
            require(atr+EPS>=1.5*cost and (votes<2 or rule.conflict=="half"),"Filtered trade filled")
            if votes>=2:
                factor /= 2
                opposed += 1
            if atr+EPS<rule.minimum*cost:
                factor /= 2
                quiet += 1
            if rule.brake and basis<=.96*peak+EPS:
                factor /= 2
                braked += 1
        trail = t["branch"]!="drive"
        require(t["factor"]==factor and t["ceiling"]==4*factor and
                trail==book.wants_trail(minute)==t["trail_eligible"],"Wrong exposure or trail")
        if trail:
            allowed.add(minute)
        tier = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)*1.75
        require(tier==t["original_tier"],"Risk tier changed")
        if t["period"]==21 and atr+EPS<8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0.,4*factor*basis/at.ask-used)
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and gross<=4*factor+EPS
                and abs(unit*t["lots"]-t["planned"])<EPS
                and abs(t["tier"]-100*min(free,risk)*unit/basis)<EPS,"Gross or ticket limit")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*day_open-EPS and
                abs(100*total/basis-t["portfolio_pct"])<EPS and
                abs(100*((cash-total)/day_open-1)-t["projected_day_pct"])<EPS,"Book/day limit")
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=book.limit,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    audit["trailing_branch"] = "swing, shock and mixed"
    factors = [t["factor"] for t in book.ledger]
    require(set(factors)<={1.,.5,.25,.125},"Unexpected reduction")
    if rule:
        audit.update(opposed=opposed,quiet=quiet,braked=braked)
    else:
        audit.update(three_quarters=0,three_eighths=0)
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,full=factors.count(1.),half=factors.count(.50),
                quarter=factors.count(.25),eighth=factors.count(.125))


def report(codes,rows,selected):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    p = idx[selected,2.]
    control = idx["J18-P35",2.]
    verdict = "met" if p["max_loss_pct"]<=10. else "missed"
    out = ["# J18 entry and exposure study | Sudden gaps","",
           f'**{selected} {verdict} the 10% gap-loss threshold.** A 2% adverse jump erased up to '
           f'{p["max_loss_pct"]:.2f}% of pre-jump equity in the model. The J18 reference lost up to '
           f'{control["max_loss_pct"]:.2f}%. These are independent shocks to the original holdings. '
           'The figures measure exposure separately from historical drawdown.',"",
           "| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","The gap columns give the largest immediate loss for each shock size. Warnings count "
            "minutes when stressed equity reaches or falls below 20% of held margin, including nonpositive "
            "marks. Consecutive minutes can involve the same positions.",
            "",
            "At submission the gross multiple divides total ask value including the new order by the "
            "smaller of balance and equity. While held it divides current bid value by net liquidation "
            "equity. Costs and price movements can lift the second measure above the order limit.",
            "",
            "## Risk checks at submission","",
            "| Strategy | 4× cap | 2× cap | 1× cap | 0.5× cap | Orders constrained by cap | Trades tightened | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        require(sum(r[k] for k in ("full","half","quarter","eighth"))==r["trades"],"Missing cap data")
        out.append(f'| {c} | {r["full"]} | {r["half"]} | {r["quarter"]} | {r["eighth"]} | '
                   f'{r["cap_reductions"]} of {r["trades"]} | {r["trailed_tickets"]} | {r["trail_updates"]} |')
    out += ["","The four cap columns count fills by the ceiling applied at submission. We count an "
            "order as constrained when the ceiling reduces the quantity before rounding down to 0.01 lots. "
            f'Under the 2% jump, every active stop was crossed at {p["crossed_all"]:,} of '
            f'{p["held_minutes"]:,} exposed minute opens for {selected}. The test assumes no fill at a '
            'price skipped by a jump.',"",
            "## Method and checks","",
            "The base candle replay covers 231 MT5 sessions from February 2 to December 22, 2026. "
            "Each account starts at $1,000 with 1:500 margin on entry quotes. After opening exits, "
            "stop changes and new fills, before each minute’s high and low, we record the entire "
            "open portfolio. For each test we start from a fresh copy and jump the bid down for buys "
            "or up for sells, rounded outward to cents. The ask stays $0.22 higher. Equity marks "
            "before and after the jump use each ticket’s executable side, with $0.10 adverse movement "
            "per fill and a $0.07 round-trip fee per ounce.",
            "",
            f'We checked the selected filter on all {p["proposals"]:,} proposed entries against '
            f'closed prices. It excluded {p["atr_rejects"]} for insufficient range and '
            f'{p["conflict_rejects"]} for opposition. We rebuilt sizing and stop decisions from '
            "completed candles and the pre-order account. "
            "The three reference ledgers matched their original engine. All nine reference gap "
            "summaries matched prior results. Larger gaps, wider spreads and delayed fills could cause "
            "larger losses. These tests estimate neither probabilities nor broker liquidation outcomes.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_j18guard_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
