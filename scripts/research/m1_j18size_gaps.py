"""J18 position size and adverse jump checks on the archived base account. Offline only."""
from math import floor
from pathlib import Path
from types import SimpleNamespace
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_u04blend as old
from m1_u04blend_followup_gaps import decide as verify_branch
from m1_u04blend_gaps import EPS,bracket,check_stops,gap,require,summarize


UNCAPPED = "JU-P35"
MAXIMA = dict(U04=None,J18=4.,JU=float("inf"),F48=4.8,F80=8.,F120=12.,A48=4.8,A80=8.,A120=12.)


class OpenSize(old.Book):
    """Original J18 exits and U04 stop budgets with a non-binding gross limit."""
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.limit = float("inf")

    def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
        tier = (.5 if self.streak>=2 else .75 if self.streak else
                2. if minute in self.strong else 1.)*1.75
        ctx = self.info[minute]
        return tier*.5 if ctx.kind=="pullback" and ctx.atr+EPS<8*spread else tier


def compare(rows):
    prior = {(t["code"],float(t["jump_pct"])):t for n in ("summary","exits")
             for t in old.read("gaps/"+n) if t["code"] in ("U04-P35","J18-P35")}
    require(len(prior)==6,"Missing earlier gap tests")
    for r in rows:
        if r["code"] in ("U04-P35","J18-P35"):
            ref = prior.pop((r["code"],r["jump_pct"]))
            require(all(r[k]==float(ref[k]) for k in
                    ("trades","held_minutes","held_days","peak_exposure","peak_gross",
                     "max_loss_pct","max_loss_usd","lowest_uncapped_mark","at_least_20_pct",
                     "crossed_any","crossed_all","margin_warning","margin_days","margin_only",
                     "nonpositive","nonpositive_days","trail_updates","tighter_minutes",
                     "eligible_tickets","trailed_tickets","cap_reductions")),"Reference mismatch")
    require(not prior,"Missing U04 or J18 results")


def inspect(model,series,ref,code):
    a,z = gap.EXT_START,gap.EXT_END
    if code in ("U04-P35","J18-P35"):
        base,plain = old.run(*ref,code,a,z)
    elif code==UNCAPPED:
        base,plain = old.base.run(*ref,"J18-P35",a,z,book_type=OpenSize)
    else:
        base,plain = model.run(*series,code,a,z)

    decisions = set()
    class Observed(gap.Observe,model.Book):
        def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
            pct = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
            if self.rule and basis>0:
                # This hook also sees decisions later rejected by margin, daily
                # and book budgets. Annotate can repeat a decision on a fill.
                m = series[0]
                i = int(m["time"].searchsorted(minute))
                at = SimpleNamespace(minute=minute,side=side)
                ctx = self.info[minute]
                features = dict(efficiency=ctx.efficiency,fast=ctx.fast,entry_atr=ctx.atr,
                                ratio=ctx.ratio,last_tr=ctx.last_tr)
                cap = limit(m,i,features,at,basis,self.closed_peak,self.rule,self.limit)
                tier = (.5 if self.streak>=2 else .75 if self.streak else
                        2. if minute in self.strong else 1.)*1.75
                if ctx.kind=="pullback" and ctx.atr+EPS<8*.22:
                    tier *= .5
                unit = abs(quote+side*.1-stop)+.17
                headroom = max(0.,cap*basis/ask-sum(p.lots for p in positions))
                require(abs(pct-min(tier,100*headroom*unit/basis))<EPS,"Sizing decision mismatch")
                decisions.add(minute)
            return pct

    r,b = model.run(*series,code,a,z,book_type=Observed)
    require(r["sessions"]==231 and b.moves==plain.moves and len(b.ledger)==len(plain.ledger)
            and all(r[k]==base[k] for k in ("trades","net","dd_pct","peak_gross","peak_book","peak_flat")),
            f"{code} replay changed")
    fields = ("opened","closed","side","entry","original_sl","sl","tp","exit","reason","lots",
              "basis","planned","usd","tier","realized_pct","gross_at_order","trail_eligible")
    for t,v in zip(b.ledger,plain.ledger):
        require(all(t[k]==v[k] for k in fields),"Execution changed")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    m,data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    audit = orders(b,m,data["U04"][1],code)
    if b.rule:
        require(b.rule==model.chosen() and all(t["opened"] in decisions for t in b.ledger),
                "Adaptive decision coverage")
    audit["adaptive_decisions"] = len(decisions)
    audit["above_four"] = sum(t["gross_at_order"]>4+EPS for t in b.ledger)
    require(audit["above_four"]==r["above_four"],"Above 4x count")
    return b.snapshots.values(),len(b.ledger),audit


def main():
    import m1_j18size as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(set(codes))==len(codes)==9 and {"U04-P35","J18-P35",UNCAPPED}<=set(codes),
            "Unexpected comparison")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    ref,series = old.prepare(study),model.prepare(study)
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
    compare(rows)
    require(len(rows)==27 and len(examples)==81 and incidents,"Missing tests")
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,list(items[0]))
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows),encoding="utf8")


def limit(m,i,t,at,basis,peak,rule,maximum):
    if not rule:
        return maximum
    # Recompute the confirmation vote from completed M5, M15, M30 and M1 candles.
    s = at.side
    def agree(n):
        z = i-at.minute//60%n
        return s*(m["close"][z-1]-m["open"][z-n])>0
    def efficiency(n):
        a = i-1-n
        path = sum(abs(m["close"][k]-m["close"][k-1]) for k in range(a+1,i))
        return (m["close"][i-1]-m["close"][a])/path if path>EPS else 0.
    net,fast = efficiency(30),efficiency(10)
    votes = sum(map(int,(agree(5),agree(15 if s==1 else 30),
                         s*net+EPS>=.20,s*fast+EPS>=.20)))
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    require(abs(t["efficiency"]-net)<EPS and abs(t["fast"]-fast)<EPS and
            atr==t["entry_atr"] and abs(t["ratio"]-ratio)<EPS and tr[-1]==t["last_tr"],
            "Completed signal context mismatch")
    if (basis<=(1-rule.brake/100)*peak+EPS or atr+EPS<1.5*.49 or ratio+EPS>=2.
            or votes==0):
        return 2.
    if (votes>=rule.votes and atr+EPS>=rule.minimum*.49 and ratio<=1.5+EPS
            and tr[-1]+EPS<2.4*atr):
        return maximum
    return 4.


def orders(book,m,plans,code):
    name = code.split("-")[0]
    maximum = MAXIMA[name]
    adaptive = name.startswith("A")
    require(book.limit==maximum and (book.rule is not None)==adaptive
            and book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected order limits")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    used_caps = []
    for minute,t in sorted(by_open.items()):
        # Settle only earlier minutes. A same-open exit blocks fresh entries,
        # and later stop or target fills on this bar cannot affect sizing.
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
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor] if p["closed"]//86400<minute//86400)
        require(abs(cash-at.cash)<EPS and abs(peak-t["order_peak"])<EPS and
                abs(basis-t["basis"])<EPS and abs(day_open-t["day_open"])<EPS
                and streak==t["streak"],"Pre-entry state mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        if name!="U04":
            verify_branch(m,i,t,basis,peak)
        trail = name!="U04" and t["branch"]!="drive"
        if trail:
            allowed.add(minute)
        require(book.wants_trail(minute)==t["trail_eligible"]==trail,"Unexpected trailing rule")
        ceiling = limit(m,i,t,at,basis,peak,book.rule,maximum)
        require(t["factor"]==1. and t["ceiling"]==ceiling,"Incorrect ceiling or changed risk tier")
        used_caps.append(ceiling)
        tier = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)*1.75
        require(t["original_tier"]==tier,"Original U04 tier changed")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        held = sum(p.lots for p in prior)
        free = max(0.,ceiling*basis/at.ask-held) if ceiling else float("inf")
        risk = basis*tier/100/unit
        gross = at.ask*(held+t["lots"])/basis
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and (ceiling is None or gross<=ceiling+EPS)
                and abs(unit*t["lots"]-t["planned"])<EPS
                and abs(t["tier"]-100*min(free,risk)*unit/basis)<EPS,"Gross or ticket limit")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*day_open-EPS and
                abs(100*total/basis-t["portfolio_pct"])<EPS and
                abs(100*((cash-total)/day_open-1)-t["projected_day_pct"])<EPS,"Book/day limit")
    # The earlier stop checker assumes a fixed 6x order cap when enabled.
    # Its stop checks apply here. Each actual ceiling was verified above.
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=None,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    audit["trailing_branch"] = "none" if name=="U04" else "swing, shock and mixed"
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=used_caps.count(2.),cap_4=used_caps.count(4.),
                cap_above_4=sum(c is not None and 4.<c<float("inf") for c in used_caps),
                uncapped=sum(c in (None,float("inf")) for c in used_caps))


def report(codes,rows):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    passed = [c for c in codes if c.startswith("A") and idx[c,2.]["max_loss_pct"]<=10.]
    status = (", ".join(passed)+" met" if passed else "No adaptive model met")
    out = ["# J18 | Exposure to sudden price gaps","",
           f"**{status} the 10% loss threshold for a hypothetical 2% adverse jump.** "
           "The percentages below show each account’s worst immediate loss relative to equity "
           "just before a jump. They describe sensitivity to the chosen shocks, separately from "
           "historical drawdown.","",
           "| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","JU keeps U04 sizing and uses J18 exits. J18 itself has a 4× limit. "
            "F48, F80 and F120 use fixed limits of 4.8×, 8× and 12×. "
            "A48, A80 and A120 use the same respective maxima with lower limits of 2× or 4×.",
            "",
            "A loss above 100% signals potential account exhaustion. It does not establish a "
            "negative account balance or a liquidation price. Warnings count minutes when stressed "
            "equity reaches or falls below 20% of the held margin, including any nonpositive marks. "
            "Consecutive observations can describe the same positions.",
            "",
            "## Adaptive limits on filled orders","",
            "| Strategy | 2× | 4× | Higher limit | Actual exposure over 4× | Orders constrained by limit | Trades tightened | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        if c.startswith("A"):
            r = idx[c,2.]
            require(r["cap_2"]+r["cap_4"]+r["cap_above_4"]==r["trades"],"Missing caps")
            out.append(f'| {c} | {r["cap_2"]} | {r["cap_4"]} | {r["cap_above_4"]} | '
                       f'{r["above_four"]} | {r["cap_reductions"]} of {r["trades"]} | '
                       f'{r["trailed_tickets"]} | {r["trail_updates"]} |')
    out += ["","The first three columns of counts show which limit applied to each fill. An order "
            "counts as constrained if the gross limit reduced the risk-based quantity before "
            "rounding down to 0.01 lots. At submission, exposure divides the ask value of all "
            "open lots including the new order by the smaller of balance and equity. While held, "
            "it divides current bid value by net liquidation equity. A later change in prices or "
            "equity can raise this ratio above the order limit.",
            "",
            "## Method and checks","",
            "Each $1,000 account uses 231 archived MT5 sessions from February 2 to December 22, 2026, "
            "with 1:500 modeled leverage. We capture all held tickets after opening fills, stop "
            "changes and exits, before the minute’s high and low. Each independent shock starts "
            "from a copy of that snapshot. The bid jumps down for buys or up for sells, rounded "
            "outward to cents. We keep the ask $0.22 higher and mark positions on their executable "
            "side, including $0.10 adverse movement per fill and a $0.07 round-trip fee per ounce "
            "in both equity marks. There is no assumed stop fill at a skipped price.",
            "",
            "We rebuilt the adaptive decisions for each fill from closed candles and the account "
            "before entry. We checked position sizes, aggregate limits, original brackets, daily "
            "budgets, live stops and every trailing change. U04 and J18 matched their original "
            "ledgers and all six prior gap summaries. JU matched a separate replay using the earlier "
            "J18 exit model with U04 risk sizing and no binding gross limit.",
            "",
            "The shocks do not estimate event probabilities, broker liquidation outcomes or future "
            "returns. Larger gaps, wider spreads or delayed fills may cause larger losses.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_j18size_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
