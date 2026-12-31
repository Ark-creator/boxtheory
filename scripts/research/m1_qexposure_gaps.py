"""Independent exposure, order size and gap checks on saved 2026 MT5 candles."""
from collections import Counter
from pathlib import Path
from math import floor
from types import SimpleNamespace
import csv
import sys


if __name__=="__main__":
    def offline(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline archive only")
    sys.addaudithook(offline)

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_qualitysize as previous
import m1_entryguard as entry
from m1_qualitysize_gaps import adjustment as prior_size,market
from m1_lab import JULY
from m1_g15exit_gaps import EPS,budget,gap,inputs,require,summarize,bracket,check_stops,verify_branch
from m1_entryguard_gaps import VETO,prior_only,vetoes

REFERENCE = ("G15D4Q","E03Q","E02")
LIMITS = {"":4.,"X48":4.8,"X60":6.,"X80":8.,"C48":4.8}
PARENT = {p+s:p for p in REFERENCE for s in LIMITS}


def reconcile(rows):
    checks = {(r["code"],float(r["jump_pct"])):r for r in previous.read("gaps/summary")
              if r["code"].split("-")[0] in REFERENCE}
    require(len(checks)==9,"Incomplete archive")
    for row in rows:
        if row["code"].split("-")[0] in REFERENCE:
            archived = checks.pop((row["code"],row["jump_pct"]))
            for key,value in archived.items():
                expected = value if key in ("code","trailing_branch") else float(value)
                require(row[key]==expected,f"Changed {row['code']} {key}")
    require(not checks,"Missing controls")


def mode(name):
    return name[len(PARENT[name]):] or "original"


def cap_at(name,factor):
    # C48 scales the eight-times maximum first, then limits the result to 4.8.
    suffix = name[len(PARENT[name]):]
    if suffix=="C48":
        return min(4.8,8.*factor)
    return LIMITS[suffix]*factor


def adjustment(name,features,basis,peak):
    original = prior_size(PARENT[name],features,basis,peak)
    return cap_at(name,original[1]),*original[1:]


def verify_quality(model,m,data):
    """Verify possible decisions, including proposals that might never fill."""
    _,plans,info = data["U04"]
    require(all(model.parent(n)==p and model.mode(n)==mode(n) for n,p in PARENT.items()),"Strategy mappings")
    checks = 0
    for i in plans:
        ctx = info[int(m["time"][i])]
        for side in (1,-1):
            for cost in (.49,.86):
                market_state = market(m,i,side,cost)
                for basis in (1000.,960.,960.01):
                    for name in PARENT:
                        cap,f,b,q,bad,restored,_ = adjustment(name,market_state,basis,1000.)
                        actual = model.size(name,ctx,side,cost,basis,1000.)
                        require(actual==(q,bad,b,f,restored)==previous.size(PARENT[name],ctx,side,cost,basis,1000.),
                                "Changed quality or reduction")
                        require(abs(cap-model.ceiling(name,f))<EPS,"Changed order limit")
                        checks += 1
    print(checks,"sizing checks across sides, costs and account bases",flush=True)


def inspect(model,series,reference,code,features,prefix,reasons):
    a,z = gap.EXT_START,gap.EXT_END
    name = code.split("-")[0]
    if name in REFERENCE:
        base,plain = previous.run(*reference,code,a,z)
    else:
        base,plain = model.run(*series,code,a,z)
    parent = PARENT[name]
    variant = parent.removesuffix("Q")
    m,data = series
    decisions,attempts = {},{}
    class Observed(gap.Observe,model.Book):
        def entry_guard(self,minute,plan,bid,ask):
            reject = features[minute][0] or reasons[minute,variant]
            require(minute not in attempts,"Repeated proposal")
            attempts[minute] = reject
            result = super().entry_guard(minute,plan,bid,ask)
            found = result if result in ("atr_cost","condition","confirmation",*VETO) else None
            require(found==reject,"Different entry gate")
            return result

        def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
            pct = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
            if basis>0:
                require(attempts[minute] is None,"Blocked proposal reached sizing")
                i = int(m["time"].searchsorted(minute))
                result = adjustment(name,market(m,i,side),basis,self.closed_peak)
                cap,factor = result[:2]
                tier = budget(self.streak,minute in self.strong)*factor
                ctx = self.info[minute]
                if ctx.kind=="pullback" and ctx.atr+EPS<8*.22:
                    tier *= .5
                unit = abs(quote+side*.1-stop)+.17
                free = max(0.,cap*basis/ask-sum(p.lots for p in positions)) if cap else float("inf")
                require(abs(spread-.22)<EPS and abs(pct-min(tier,100*free*unit/basis))<EPS
                        and decisions.setdefault(minute,result)==result,
                        f"Size mismatch {code} {gap.stamp(minute)}")
            return pct

    r,b = model.run(*series,code,a,z,book_type=Observed)
    require(r["sessions"]==231 and len(b.moves)==len(plain.moves) and len(b.ledger)==len(plain.ledger)
            and all(all(v[k]==w[k] for k in w) for v,w in zip(b.moves,plain.moves))
            and all(r[k]==base[k] for k in ("trades","net","dd_pct","peak_gross","peak_book","peak_flat")),
            f"Changed replay {code}")
    fields = ("opened","closed","side","entry","original_sl","sl","tp","exit","reason","lots",
              "basis","planned","usd","tier","realized_pct","gross_at_order","trail_eligible",
              "ceiling","factor","original_tier","streak","strong")
    for t,v in zip(b.ledger,plain.ledger):
        require(t["parent"]==parent and t["exposure_mode"]==mode(name) and all(t[k]==v[k] for k in fields),"Changed fill")
    short,earlier = model.run(*prefix,code,a,JULY)
    require(b.rejected=={t:k for t,k in attempts.items() if k in VETO} and
            earlier.rejected=={t:k for t,k in b.rejected.items() if t<JULY},
            "Different rejections")
    require(short["sessions"]==106 and earlier.ledger==[t for t in b.ledger if t["opened"]<JULY]
            and earlier.moves==[v for v in b.moves if v["moved"]<gap.stamp(JULY)],
            "Appending later prices changed earlier fills or stops")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    require(set(attempts)==set(features),"Missing proposals")
    require(b.name=="G15D4" and b.variant==variant and b.model==name,"Account mapping")
    audit = orders(b,m,data["U04"][1],name,decisions)
    require(audit["over_original"]==r["over_original"] and audit["clipped"]==r["clipped"]
            and audit["lowered"]==r["trimmed"],"Capacity or factor counts changed")
    audit["earlier_fills"] = len(earlier.ledger)
    counts = Counter(attempts.values())
    audit.update(proposals=len(attempts),atr_rejects=counts["atr_cost"],
                 volatility_rejects=counts["condition"],size_decisions=len(decisions),
                 **{k:counts[k] for k in VETO})
    return b.snapshots.values(),len(b.ledger),audit


def orders(book,m,plans,name,decisions):
    require(book.limit==cap_at(name,1.) and book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    counts = Counter()
    caps = Counter()
    changes = Counter()
    clipped = with_open = over_original = 0
    for minute,t in sorted(by_open.items()):
        # Only prior minutes have settled when a new order is sized.
        while cursor<len(book.ledger) and book.ledger[cursor]["closed"]<minute:
            pnl = book.ledger[cursor]["usd"]
            cash += pnl
            peak = max(peak,cash)
            if pnl:
                streak = streak+1 if pnl<0 else 0
            cursor += 1
        at = book.snapshots[minute]
        with_open += int(len(at.holdings)>1)
        positions = [p for p in at.holdings if p.opened!=minute]
        mark = at.bid if at.side==1 else at.ask
        basis = min(cash,cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in positions))
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor] if p["closed"]//86400<minute//86400)
        require(abs(cash-at.cash)<EPS and abs(peak-t["order_peak"])<EPS and
                abs(basis-t["basis"])<EPS and abs(day_open-t["day_open"])<EPS
                and streak==t["streak"],"Pre-entry account mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        verify_branch(m,i,t,basis,peak)
        require(book.wants_trail(minute) and t["trail_eligible"],"Missing trailing eligibility")
        allowed.add(minute)
        result = adjustment(name,market(m,i,at.side),basis,peak)
        ceiling,factor,original,score,adverse,restored,mode = result
        require(result==decisions[minute] and
                (t["original_factor"],t["quality"],t["adverse"],t["restored"],t["sizing_mode"])==result[2:],
                "Earlier prices or account state disagree with submitted quality")
        require(not restored and factor<=original,"Unexpected restoration or risk increase")
        changes["cut" if factor<original else "raised" if factor>original else "same"] += 1
        require(abs(t["ceiling"]-ceiling)<EPS and abs(t["factor"]-factor)<EPS
                and 0<ceiling<=book.limit and 0<factor<=1,"Out of bounds order")
        clipped += int(name.endswith("C48") and 8*factor>4.8+EPS)
        counts[factor] += 1
        caps[ceiling] += 1
        tier = budget(streak,t["strong"])
        require(tier==t["original_tier"],"U04 risk tier changed")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0.,ceiling*basis/at.ask-used)
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        over_original += int(gross>4*factor+EPS)
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and gross<=ceiling+EPS
                and abs(unit*t["lots"]-t["planned"])<EPS
                and abs(t["tier"]-100*min(free,risk)*unit/basis)<EPS,"Volume or gross mismatch")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*day_open-EPS and
                abs(100*total/basis-t["portfolio_pct"])<EPS and
                abs(100*((cash-total)/day_open-1)-t["projected_day_pct"])<EPS,"Book or day budget")
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=None,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    require(sum(counts.values())==len(book.ledger),"Order count")
    return dict(**audit,clipped=clipped,with_open=with_open,over_original=over_original,
                peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=caps[2.],cap_4=caps[4.],
                cap_above_4=sum(n for c,n in caps.items() if c>4),uncapped=0,
                lowered=changes["cut"],restored=changes["raised"],unchanged=changes["same"],
                above_four=sum(t["gross_at_order"]>4+EPS for t in book.ledger),
                full=counts[1.],half=counts[.5],quarter=counts[.25],eighth=counts[.125],
                drives=sum(t["branch"]=="drive" for t in book.ledger))


def main():
    import m1_qexposure as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==len(set(codes))==15 and {c.split("-")[0]for c in codes}==set(PARENT),"Unexpected panel")
    bars = gap.load_extension()[0]
    study = gap.engine(bars,gap.EXT_END)
    ref,series = previous.prepare(study),model.prepare(study)
    prefix = prior_only(model,bars,series)
    m,data = series
    plans = data["U04"][1]
    require(plans==ref[1]["U04"][1],"Different signals")
    features = {int(m["time"][i]):inputs(m,i,p.side) for i,p in plans.items()}
    reasons = vetoes(entry,series)
    verify_quality(model,m,data)
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,audit = inspect(model,series,ref,code,features,prefix,reasons)
        prev = None
        for q in gap.BPS:
            row,details,flags = summarize(code,q,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k]>=prev[k] for k in
                    ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                    "Non-monotonic stress severity")
            exposed = sum(gap.shock(at,q)["lost_pct"]>10+EPS for at in views)
            rows.append(dict(**row,**audit,over_ten=exposed))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],
              row["nonpositive"],audit["above_four"],audit["trail_updates"],flush=True)
    reconcile(rows)
    require(len(rows)==45 and len(examples)==135,"Incomplete panel")
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(dict.fromkeys(k for r in items for k in r)) if items else [
            k for k in examples[0] if k!="measure"]
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows),encoding="utf8")


def report(codes,rows):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# Higher position limits and sudden gold price gaps","",
           "We moved gold against all positions at each exposed minute open. Each gap column shows "
           "the largest immediate loss as a share of equity just before the move. The study limit "
           "is a loss of 10% of equity in the 2% price jump.","",
           "| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["over_ten"]} | {d["nonpositive"]} |')
    warnings = sum(r["margin_warning"] for r in rows)
    out += ["","The last two columns count exposed minutes in the 2% shock where more than 10% of "
            "equity was lost or where the stressed equity mark was nonpositive. Adjacent minutes "
            "may involve the same positions. Repeated shocks on a position are separate tests.","",
            f"Across all rows {warnings} observations reached or fell below the warning threshold "
            "of 20% of margin held. Margin uses 1:500 leverage on entry quotes.","",
            "## What changed at entry","",
            "| Strategy | Above original cap | Actually over 4× | C48 limited | Existing lots | Size limited by cap | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        require(r["above_four"]<=r["cap_above_4"]<=r["trades"],"Cap counts")
        out.append(f'| {c} | {r["over_original"]} | {r["above_four"]} | {r["clipped"]} | '
                   f'{r["with_open"]} | {r["cap_reductions"]} | {r["trail_updates"]} |')
    out += ["","The first count records fills that exceeded four times the sizing factor at that "
            "account state. The second counts those above 4× in absolute terms. The C48 column counts orders for which "
            "8 times the sizing factor exceeded 4.8. The existing lots column counts fills placed "
            "while another position was open. A cap constrains size when it reduces the risk-based "
            "quantity before lot rounding.","",
            "A 50% sizing factor allows up to 2.4× for X48, 4× for X80 and 4× for C48. At full size "
            "C48 and X48 both permit up to 4.8×. The stop risk budget stays unchanged.","",
            "At submission the gross multiple divides total ask value including the new order by "
            "the smaller of equity and balance. While held it divides current bid value by net "
            "liquidation equity. Changes in price and costs can lift it above the original cap.","",
            "All models permit trailing on every entry. "
            "A single position can have multiple stop changes. A tightened stop may still be "
            "crossed in a jump.","","## Method and limits","",
            "The candle replay covers 231 archived MT5 sessions from February 2 to December 22, "
            "2026. Each account starts with $1,000. We check the entire book immediately after "
            "opening fills, exits and stop changes, before each minute’s high and low. A fresh "
            "copy takes each jump. Bid falls for buys and rises for sells, rounded outward to "
            "cents. The ask stays $0.22 higher. Both equity marks use the executable side and "
            "include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. "
            "There is no assumed execution at a skipped stop price.","",
            "We independently checked quality scores and size factors on both sides of each "
            "proposal at $0.49 and $0.86 total cost per ounce. With a $1,000 prior peak, we "
            "tested sizing bases of $1,000, $960 and $960.01 to include the exact 4% drawdown "
            "threshold. The gap results use the base-cost portfolios only.","",
            "We removed July and later prices and reran all fifteen accounts. Earlier proposals, "
            "rejections, fills and trailing stops were unchanged. We reconstructed sizing from completed "
            "candles and the pre-order account. We checked proposals, initial brackets, daily and "
            "combined risk, order sizes, open quantities and individual stop changes. Three control "
            "ledgers and nine control gap tests matched the earlier sizing study.","",
            "These hypothetical losses measure sensitivity to a jump at the observed exposures. "
            "They do not estimate event probabilities, realized drawdown or broker liquidation. "
            "A larger jump, a wider spread or a delayed exit could increase losses.","",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "","Reproduce with the private archives and `scripts/research/m1_qexposure_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
