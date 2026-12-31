"""Check archived G15D4 exit trials, position sizing and hypothetical price gaps."""
from collections import Counter
from math import floor
from pathlib import Path
from types import SimpleNamespace
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_j18size as sizing
import m1_j18guard as guards
from m1_j18size_gaps import EPS,bracket,check_stops,gap,require,summarize,verify_branch

REFERENCE = {"G15D4":guards,"J18":guards,"F48":sizing,"U04":sizing}
LIMIT = {"G15D4":4.,"J18":4.,"F48":4.8,"U04":None,"G48":4.8,"GJ4":4.,"GJ48":4.8}
PROTECTED = ("G15D4","G48","GJ4","GJ48")


def reconcile(rows):
    checks = {(r["code"],float(r["jump_pct"])):r for name,old in REFERENCE.items()
              for r in old.read("gaps/summary") if r["code"]==name+"-P35"}
    require(len(checks)==12,"Missing earlier gap results")
    for row in rows:
        if row["code"].split("-")[0] in REFERENCE:
            archived = checks.pop((row["code"],row["jump_pct"]))
            for key,value in archived.items():
                if value and key not in ("three_quarters","three_eighths","adaptive_decisions"):
                    expected = value if key in ("code","trailing_branch") else float(value)
                    require(row[key]==expected,f"Changed {row['code']} {key}")
    require(not checks,"Missing controls")


def inputs(m,i,s):
    """Only completed M1 prices enter these features."""
    require(i>=75 and m["time"][i]-m["time"][i-75]==4500,"Missing price")
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    def confirms(n):
        z = i-int(m["time"][i])//60%n
        return s*(m["close"][z-1]-m["open"][z-n])>0
    weak = not (confirms(5) and confirms(15 if s==1 else 30))
    noisy = ratio>1.5+EPS or atr+EPS<3*.49
    reject = "atr_cost" if atr+EPS<2*.49 else "condition" if ratio+EPS>=2. else None
    return reject,weak,noisy


def decision(name,features,basis,peak):
    maximum = LIMIT[name]
    if name not in PROTECTED:
        return maximum,1.
    reject,weak,noisy = features
    require(not reject,"Filtered proposal reached sizing")
    factor = .5**sum(map(int,(weak,noisy,basis<=.96*peak+EPS)))
    return maximum*factor,factor


def budget(streak,strong):
    return (.5 if streak>=2 else .75 if streak else 2. if strong else 1.)*1.75


def inspect(model,series,reference,code,features):
    a,z = gap.EXT_START,gap.EXT_END
    name = code.split("-")[0]
    if name in REFERENCE:
        base,plain = REFERENCE[name].run(*reference,code,a,z)
    else:
        base,plain = model.run(*series,code,a,z)
    m,data = series
    decisions,attempts = {},{}
    class Observed(gap.Observe,model.Book):
        def entry_guard(self,minute,plan,bid,ask):
            result = super().entry_guard(minute,plan,bid,ask)
            reject = features[minute][0] if name in PROTECTED else None
            found = result if result in ("atr_cost","condition","confirmation") else None
            require(minute not in attempts and found==reject,"Different entry gate")
            attempts[minute] = reject
            return result

        def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
            pct = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
            if basis>0:
                cap,factor = decision(name,features[minute],basis,self.closed_peak)
                tier = budget(self.streak,minute in self.strong)*factor
                ctx = self.info[minute]
                if ctx.kind=="pullback" and ctx.atr+EPS<8*.22:
                    tier *= .5
                unit = abs(quote+side*.1-stop)+.17
                free = max(0.,cap*basis/ask-sum(p.lots for p in positions)) if cap else float("inf")
                require(abs(spread-.22)<EPS and abs(pct-min(tier,100*free*unit/basis))<EPS
                        and decisions.setdefault(minute,(cap,factor))==(cap,factor),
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
        require(all(t[k]==v[k] for k in fields),"Changed fill")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    require(set(attempts)==set(features),"Missing proposals")
    audit = orders(b,m,data["U04"][1],name,decisions)
    counts = Counter(attempts.values())
    audit.update(proposals=len(attempts),atr_rejects=counts["atr_cost"],
                 volatility_rejects=counts["condition"],size_decisions=len(decisions))
    return b.snapshots.values(),len(b.ledger),audit


def orders(book,m,plans,name,decisions):
    require(book.limit==LIMIT[name] and book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    counts = Counter()
    caps = Counter()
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
        positions = [p for p in at.holdings if p.opened!=minute]
        mark = at.bid if at.side==1 else at.ask
        basis = min(cash,cash+sum(p.lots*(at.side*(mark-p.entry)-.17) for p in positions))
        day_open = 1000.+sum(p["usd"] for p in book.ledger[:cursor] if p["closed"]//86400<minute//86400)
        require(abs(cash-at.cash)<EPS and abs(peak-t["order_peak"])<EPS and
                abs(basis-t["basis"])<EPS and abs(day_open-t["day_open"])<EPS
                and streak==t["streak"],"Pre-entry account mismatch")
        i = int(m["time"].searchsorted(minute))
        unit = bracket(m,i,plans[i],at,t)
        if name!="U04":
            verify_branch(m,i,t,basis,peak)
        trail = name in ("G15D4","G48") or (name!="U04" and t["branch"]!="drive")
        if trail:
            allowed.add(minute)
        require(book.wants_trail(minute)==t["trail_eligible"]==trail,"Trailing eligibility")
        ceiling,factor = decision(name,inputs(m,i,at.side),basis,peak)
        require((t["ceiling"],t["factor"])==(ceiling,factor)==decisions[minute],"Order ceiling")
        counts[factor] += 1
        caps[ceiling] += 1
        tier = budget(streak,t["strong"])
        require(tier==t["original_tier"],"U04 risk tier changed")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0.,ceiling*basis/at.ask-used) if ceiling else float('inf')
        risk = basis*tier*factor/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and (ceiling is None or gross<=ceiling+EPS)
                and abs(unit*t["lots"]-t["planned"])<EPS
                and abs(t["tier"]-100*min(free,risk)*unit/basis)<EPS,"Volume or gross mismatch")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*day_open-EPS and
                abs(100*total/basis-t["portfolio_pct"])<EPS and
                abs(100*((cash-total)/day_open-1)-t["projected_day_pct"])<EPS,"Book or day budget")
    # The old stop verifier assumes a 6x cap. We checked each real limit
    # above and independently supply the eligibility for each opening.
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=None,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    if name in ("GJ4","GJ48","J18","F48"):
        audit["trailing_branch"] = "swing, shock and mixed"
    require(sum(counts[k] for k in (1.,.5,.25,.125))==len(book.ledger),"Order count")
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=caps[2.],cap_4=caps[4.],
                cap_above_4=caps[4.8],uncapped=caps[None],
                above_four=sum(t["gross_at_order"]>4+EPS for t in book.ledger),
                full=counts[1.],half=counts[.5],quarter=counts[.25],eighth=counts[.125],
                drives=sum(t["branch"]=="drive" for t in book.ledger))


def main():
    import m1_g15exit as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==len(set(codes))==7 and {c.split("-")[0]for c in codes}==set(LIMIT),"Unexpected panel")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    ref,series = sizing.prepare(study),model.prepare(study)
    m,data = series
    plans = data["U04"][1]
    require(plans==ref[1]["U04"][1],"Different signals")
    features = {int(m["time"][i]):inputs(m,i,p.side) for i,p in plans.items()}
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,audit = inspect(model,series,ref,code,features)
        prev = None
        for q in gap.BPS:
            row,details,flags = summarize(code,q,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k]>=prev[k] for k in
                    ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                    "Non-monotonic stress severity")
            rows.append(dict(**row,**audit))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],
              row["nonpositive"],audit["above_four"],audit["trail_updates"],flush=True)
    reconcile(rows)
    require(len(rows)==21 and len(examples)==63,"Incomplete panel")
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
    out = ["# Exposure and sudden price gaps for G15D4 and J18 exits","",
           "We moved gold against all positions at each exposed minute open. Each gap column shows "
           "the largest immediate loss as a share of equity just before the move. The study limit "
           "is a loss of 10% of equity in the 2% price jump.","",
           "| Strategy | Fills | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","A loss above 100% means the hypothetical move could exhaust the account. "
            "The uncapped mark cannot establish a broker liquidation price or a negative balance.",
            "","Warnings count minute opens where stressed equity is at or below 20% of "
            "margin held at the time, including nonpositive marks. Consecutive minutes can involve "
            "the same tickets. We calculate margin at 1:500 on the entry quote.","",
            "## Order size and route checks","",
            "| Strategy | Full risk | Half | Quarter | Eighth | Above 4× | Cap constrained |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        out.append(f'| {c} | {r["full"]} | {r["half"]} | {r["quarter"]} | {r["eighth"]} | '
                   f'{r["above_four"]} | {r["cap_reductions"]} of {r["trades"]} |')
    out += ["","Each risk fraction scales the normal ticket budget and gross ceiling together. "
            "Full risk means no additional reduction under G15D4. The underlying budget still "
            "varies with signal quality and previous losses. The last column counts fills where "
            "the ceiling reduced size before rounding down to 0.01 lots.","",
            "At submission the gross multiple divides total ask value including the new order by "
            "the smaller of equity and balance. While held it divides current bid value by net "
            "liquidation equity. Changes in price and costs can lift it above the original cap.","",
            "## Stop changes","",
            "| Strategy | Drives | Eligible tickets | Tickets tightened | Changes |",
            "|---|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        drives = "—" if c=="U04-P35" else str(r["drives"])
        out.append(f'| {c} | {drives} | {r["eligible_tickets"]} | {r["trailed_tickets"]} | '
                   f'{r["trail_updates"]} |')
    out += ["","G15D4 and G48 allow trailing on every entry. GJ4, GJ48, F48 and J18 keep the "
            "original stop on sustained directional moves. U04 keeps the original stop throughout. "
            "A single position can have multiple stop changes. A tightened stop may still be "
            "crossed in a jump.","","## Method and limits","",
            "The candle replay covers 231 archived MT5 sessions from February 2 to December 22, "
            "2026. Each account starts with $1,000. We check the entire book immediately after "
            "opening fills, exits and stop changes, before each minute’s high and low. A fresh "
            "copy takes each jump. Bid falls for buys and rises for sells, rounded outward to "
            "cents. The ask stays $0.22 higher. Both equity marks use the executable side and "
            "include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. "
            "There is no assumed execution at a skipped stop price.","",
            "We reconstructed confirmation, volatility and account reductions from completed "
            "candles and the pre-order account. We checked proposals, initial brackets, daily and "
            "combined risk, order sizes, open quantities and individual stop changes. Four control "
            "ledgers and twelve control gap tests matched their earlier studies.","",
            "These hypothetical losses measure sensitivity to a jump at the observed exposures. "
            "They do not estimate event probabilities, realized drawdown or broker liquidation. "
            "A larger jump, a wider spread or a delayed exit could increase losses.","",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "","Reproduce with the private archives and `scripts/research/m1_g15exit_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
