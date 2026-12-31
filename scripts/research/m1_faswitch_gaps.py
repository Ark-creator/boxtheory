"""Offline position-size audit and one independent jump at each exposed M1 open."""
from collections import Counter
from math import floor
from pathlib import Path
import csv
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_j18size as prior
from m1_j18size_gaps import EPS,bracket,gap,require,summarize,verify_branch

REF = ("J18-P35","F120-P35","A120-P35")


def reconcile(rows):
    checks = {(r["code"],float(r["jump_pct"])):r for r in prior.read("gaps/summary")
              if r["code"] in REF}
    require(len(checks)==9,"Missing old controls")
    for row in rows:
        if row["code"] in REF:
            archived = checks.pop((row["code"],row["jump_pct"]))
            for key,value in archived.items():
                if key not in ("code","trailing_branch","adaptive_decisions"):
                    require(row[key]==float(value),f"Changed {row['code']} {key}")
    require(not checks,"Incomplete controls")


def inspect(model,series,reference,code):
    a,z = gap.EXT_START,gap.EXT_END
    if code in REF:
        base,plain = prior.run(*reference,code,a,z)
    else:
        base,plain = model.run(*series,code,a,z)
    m,data = series
    decisions = {}
    class Observed(gap.Observe,model.Book):
        def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
            pct = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
            if basis>0:
                i = int(m["time"].searchsorted(minute))
                expected = decision(code,m,i,side,basis,self.closed_peak,data["U04"][1][i].period==23)
                cap = expected[0]
                tier = budget(self.streak,minute in self.strong)
                ctx = self.info[minute]
                if ctx.kind=="pullback" and ctx.atr+EPS<8*.22:
                    tier *= .5
                unit = abs(quote+side*.1-stop)+.17
                headroom = max(0.,cap*basis/ask-sum(p.lots for p in positions))
                require(abs(spread-.22)<EPS and abs(pct-min(tier,100*headroom*unit/basis))<EPS
                        and decisions.setdefault(minute,expected)==expected,
                        f"Sizing proposal mismatch {code} {gap.stamp(minute)}")
            return pct

    r,b = model.run(*series,code,a,z,book_type=Observed)
    require(r["sessions"]==231 and len(b.moves)==len(plain.moves)
            and all(all(v[k]==w[k] for k in w) for v,w in zip(b.moves,plain.moves)) and len(b.ledger)==len(plain.ledger)
            and all(r[k]==base[k] for k in ("trades","net","dd_pct","peak_gross","peak_book","peak_flat")),
            f"Changed replay {code}")
    fields = ("opened","closed","side","entry","original_sl","sl","tp","exit","reason","lots",
              "basis","planned","usd","tier","realized_pct","gross_at_order","trail_eligible")
    for t,v in zip(b.ledger,plain.ledger):
        require(all(t[k]==v[k] for k in fields),"Changed fill")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    audit = orders(b,m,data["U04"][1],code,decisions)
    return b.snapshots.values(),len(b.ledger),audit


def budget(streak,strong):
    return (.5 if streak>=2 else .75 if streak else 2. if strong else 1.)*1.75


def main():
    import m1_faswitch as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==len(set(codes))==8 and set(REF)<=set(codes),"Unexpected panel")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    ref,series = prior.prepare(study),model.prepare(study)
    breakouts(study,series,ref)
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,audit = inspect(model,series,ref,code)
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
    require(len(rows)==24 and len(examples)==72,"Incomplete panel")
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(dict.fromkeys(k for r in items for k in r)) if items else [
            k for k in examples[0] if k!="measure"]
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows),encoding="utf8")


def confirms(m,i,side,n):
    z = i-int(m["time"][i])//60%n
    return side*(m["close"][z-1]-m["open"][z-n])>0


def efficiency(m,i,n):
    delta = np.diff(m["close"][i-1-n:i])
    path = sum(abs(delta))
    return (m["close"][i-1]-m["close"][i-1-n])/path if path>EPS else 0.


def breakouts(study,series,reference):
    """Check the additions against prior raw bars and the preserved original proposals."""
    m,data = series
    old,original,_ = reference[1]["U04"]
    args,plans,info = data["U04"]
    require(all(plans[i]==p for i,p in original.items()),"Changed original signal")
    added = set(plans)-set(original)
    require(added,"No added signals")
    times = {int(m["time"][i]) for i in added}
    require(args[3]==old[3]-times and data["original"][0][3]==old[3],
            "Breakout bonus or changed original tier")
    h,four = study.f.h,study.f.f
    for i in added:
        p = plans[i]
        s,t = p.side,int(m["time"][i])
        j,k = (int(np.searchsorted(bars["time"],t-step,side="right"))
               for bars,step in ((h,3600),(four,14400)))
        hour = s*h["close"][j-50:j]
        high = s*four["close"][k-25:k]
        require(j>=50 and k>=25 and hour[-1]>np.mean(hour[-25:])>np.mean(hour)
                and high[-1]>np.mean(high) and confirms(m,i,s,5) and confirms(m,i,s,15),
                "Higher timeframe disagrees")
        edge = s*m["high" if s==1 else "low"][i-31:i]
        c = s*m["close"][i-1]
        width = m["high"][i-1]-m["low"][i-1]
        require(p.period==23 and info[t].kind=="breakout" and c>max(edge[:-1])
                and c-s*m["open"][i-1]+EPS>=.4*p.atr and edge[-1]-c<=.25*width+EPS
                and s*efficiency(m,i,30)+EPS>=.20,"Breakout confirmation")
    print(len(original),"original and",len(added),"new signals checked",flush=True)


def decision(code,m,i,s,basis,peak,added):
    """Recompute the volatility guards, route and order ceiling from completed bars."""
    name = code.split("-")[0]
    require(i>=75 and int(m["time"][i]-m["time"][i-75])==4500,"Missing history")
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    net,fast = efficiency(m,i,30),efficiency(m,i,10)
    votes = sum(map(int,(confirms(m,i,s,5),confirms(m,i,s,15 if s==1 else 30),
                         s*net+EPS>=.20,s*fast+EPS>=.20)))
    maximum = 4.8 if name=="M48" else 12.
    drop = basis<=.96*peak+EPS
    volatile = ratio>1.5+EPS or tr[-1]+EPS>=2.4*atr
    reject = atr+EPS<1.5*.49 or ratio+EPS>=2
    if drop or reject or votes==0:
        adaptive = 2.
    elif votes>=2 and atr+EPS>=3*.49 and not volatile:
        adaptive = maximum
    else:
        adaptive = 4.
    if code in REF:
        require(not added,"Unexpected added signal")
        return {"J18":4.,"A120":adaptive,"F120":12.}[name],"reference"
    require(not reject,"Volatility gate changed")
    if volatile or drop:
        return 2.,"guard"
    if added:
        return adaptive,"trend"
    delta = np.diff(m["close"][i-31:i])
    turns = sum(x*y<0 for x,y in zip(delta,delta[1:]))
    if (turns>=10 and abs(net)<=.20+EPS and atr+EPS>=3*.49
            and s*(m["close"][i-1]-m["open"][i-1])>0):
        return (adaptive if name.endswith("D2") else maximum),"swing"
    return adaptive,"adaptive"


def policy(code,route,branch):
    if not code.split("-")[0].endswith("D3"):
        rules = {"guard":(1.,1.25),"swing":(1.25,1.5),"trend":(2.,2.5)}
        if route in rules:
            return rules[route]
    return (1.75,2.) if branch!="drive" else None


def orders(book,m,plans,code,decisions):
    require(book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    policies = {}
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
        verify_branch(m,i,t,basis,peak)
        added = t["period"]==23
        require(added==(t["kind"]=="breakout") and (not added or
                (not t["strong"] and not code.startswith("D1"))),"Trend entry flag")
        ceiling,label = decision(code,m,i,at.side,basis,peak,added)
        require(t["pattern"]==label and t["factor"]==1. and t["ceiling"]==ceiling
                and decisions[minute]==(ceiling,label),"Order ceiling or route")
        policies[minute] = policy(code,label,t["branch"])
        require(book.wants_trail(minute)==t["trail_eligible"]==(policies[minute] is not None),
                "Trailing eligibility")
        counts[label] += 1
        caps[ceiling] += 1
        tier = budget(streak,t["strong"])
        require(tier==t["original_tier"],"U04 risk tier changed")
        if t["period"]==21 and t["entry_atr"]+EPS<8*.22:
            tier *= .5
        used = sum(p.lots for p in positions)
        free = max(0.,ceiling*basis/at.ask-used)
        risk = basis*tier/100/unit
        gross = at.ask*(used+t["lots"])/basis
        require(t["lots"]==min(1000.,floor(100*min(free,risk)+1.e-10)/100)
                and abs(t["gross_at_order"]-gross)<EPS and gross<=ceiling+EPS
                and abs(unit*t["lots"]-t["planned"])<EPS
                and abs(t["tier"]-100*min(free,risk)*unit/basis)<EPS,"Volume or gross mismatch")
        constrained += int(free<risk-EPS)
        total = sum(by_open[p.opened]["planned"] for p in at.holdings)
        require(total<=basis*.04+EPS and cash-total>=.96*day_open-EPS and
                abs(100*total/basis-t["portfolio_pct"])<EPS and
                abs(100*((cash-total)/day_open-1)-t["projected_day_pct"])<EPS,"Book or day budget")
    audit = check_stops(book,m,policies)
    require(sum(caps[n] for n in (2.,4.,4.8,12.))==len(book.ledger)==len(policies),
            "Order count mismatch")
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=caps[2.],cap_4=caps[4.],
                cap_above_4=caps[4.8]+caps[12.],uncapped=0,
                above_four=sum(t["gross_at_order"]>4+EPS for t in book.ledger),
                size_decisions=len(decisions),reference=counts["reference"],guard=counts["guard"],
                swing=counts["swing"],trend=counts["trend"],adaptive=counts["adaptive"],
                breakout_entries=sum(t["period"]==23 for t in book.ledger))


def check_stops(book,m,policies):
    tickets = {t["opened"]:t for t in book.ledger}
    allowed = {o for o in tickets if policies[o] is not None}
    require(allowed=={o for o,t in tickets.items() if t["trail_eligible"]},"Eligibility mismatch")
    stops = {o:t["original_sl"] for o,t in tickets.items()}
    moved = set()
    log = {(q["opened"],q["moved"]):q for q in book.moves}
    require(len(log)==len(book.moves)==book.trail_updates,"Duplicate or missing trail updates")
    tighter_minutes = 0
    for minute,at in book.snapshots.items():
        side = at.side
        price = at.bid if side==1 else at.ask
        for p in at.holdings:
            t = tickets[p.opened]
            require(side==t["side"] and p.entry==t["entry"] and
                    min(side*(price-p.stop),side*(t["tp"]-price))>0,"Open bracket mismatch")
            before = expected = stops[p.opened]
            policy = policies[p.opened]
            if (policy and p.opened<minute and
                    side*(price-p.entry)+EPS>=policy[0]*abs(p.entry-t["original_sl"])):
                i = int(m["time"].searchsorted(minute))
                require(i>=15 and minute-m["time"][i-15]==900,"Missing trailing history")
                atr = round(sum(max(m["high"][j],m["close"][j-1])-
                                min(m["low"][j],m["close"][j-1]) for j in range(i-14,i))/14,8)
                candidate = side*floor((side*price-policy[1]*atr)*100+1.e-9)/100
                if (side*(candidate-before)>EPS and
                        side*(candidate-p.entry)+EPS>=at.slip+at.fee and
                        min(side*(price-candidate),side*(t["tp"]-price))>=.20-EPS):
                    expected = candidate
                    q = log.pop((gap.stamp(p.opened),gap.stamp(minute)))
                    require((q["side"],q["old"],q["new"],q["price"],q["atr"])==
                            (side,before,expected,price,atr),"Trailing log differs from quote")
                    require((q["trigger"],q["distance"])==policy,"Changed stop policy")
                    moved.add(p.opened)
            require(p.stop==expected,"Unexpected live stop")
            stops[p.opened] = expected
        tighter_minutes += int(any(p.opened in moved for p in at.holdings))
    require(not log and moved<=allowed and all(t["sl"]==stops[o] for o,t in tickets.items()),
            "Unmatched final stops")
    return dict(trail_updates=book.trail_updates,tighter_minutes=tighter_minutes,
                eligible_tickets=len(allowed),trailed_tickets=len(moved))


def report(codes,rows):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# Exposure and sudden price gaps for the F120 and A120 switch","",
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
    out += ["","Warnings count minute opens where stressed equity is at or below 20% of "
            "margin held at the time, including nonpositive marks. Consecutive minutes can involve "
            "the same tickets. We calculate margin at 1:500 on the entry quote.","",
            "## Order size and route checks","",
            "| Strategy | 2× cap | 4× cap | Higher cap | Exposure over 4× | Constrained orders | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        out.append(f'| {c} | {r["cap_2"]} | {r["cap_4"]} | {r["cap_above_4"]} | {r["above_four"]} | '
                   f'{r["cap_reductions"]} of {r["trades"]} | {r["trail_updates"]} |')
    out += ["","We checked the value of all open lots including each new order at the ask, "
            "divided by the smaller of equity and balance. A cap constrains an order if it reduces "
            "its risk-based quantity before rounding down to 0.01 lots. While held, the multiple is "
            "the current bid value divided by net liquidation equity. Price changes and costs can "
            "lift it above the original cap.","",
            "| Strategy | Protected | Swing | Trend | Adaptive | Added breakout entries |",
            "|---|---:|---:|---:|---:|---:|"]
    for c in codes:
        if c in REF:
            continue
        r = idx[c,2.]
        require(sum(r[k] for k in ("guard","swing","trend","adaptive"))==r["trades"],
                "Missing routes")
        out.append(f'| {c} | {r["guard"]} | {r["swing"]} | {r["trend"]} | {r["adaptive"]} | '
                   f'{r["breakout_entries"]} |')
    out += ["","The first four counts are the decisions at entry. The final count includes "
            "all new breakout trades, even those assigned to the protected route. D1 omits new "
            "entries, D2 uses adaptive size on swings and D3 uses J18 trailing on every route.",
            "","## Method and limits","",
            "The candle replay covers 231 archived MT5 sessions from February 2 to December 22, "
            "2026. Each account starts with $1,000. We check the entire book immediately after "
            "opening fills, exits and stop changes, before each minute’s high and low. A fresh "
            "copy takes each jump. Bid falls for buys and rises for sells, rounded outward to "
            "cents. The ask stays $0.22 higher. Both equity marks use the executable side and "
            "include $0.10 adverse movement per fill plus a $0.07 round-trip fee per ounce. "
            "There is no assumed execution at a skipped stop price.","",
            "We reconstructed the breakout confirmations, sizing and route choices from closed "
            "candles and the pre-order account. We verified that added breakouts received no "
            "strong-signal bonus. We checked the initial brackets, daily and total "
            "risk budgets, open quantities and each trailing stop change. Three control ledgers "
            "and nine control gap tests matched the earlier sizing study.","",
            "These hypothetical losses measure sensitivity to a jump at the observed exposures. "
            "They do not estimate event probabilities, realized drawdown or broker liquidation. "
            "A larger jump, a wider spread or a delayed exit could increase losses.","",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "","Reproduce with the private archives and `scripts/research/m1_faswitch_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
