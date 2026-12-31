"""Independent order size and sudden price checks on saved 2026 MT5 candles."""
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
import m1_entryguard as previous
from m1_lab import JULY
from m1_g15exit_gaps import EPS,budget,gap,inputs,require,summarize,bracket,check_stops,verify_branch
from m1_entryguard_gaps import VETO,prior_only,vetoes

REFERENCE = ("G15D4","E02","E03")
PARENT = {p+s:p for p in REFERENCE for s in ("","U","Q","R")}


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


def market(m,i,s,cost=.49):
    """Use only prior OHLC and completed M5, M15 and M30 bodies."""
    # The common base inputs include the independent prior 60 true ranges.
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    noisy = atr/(sum(tr[:60])/60)>1.5+EPS or atr+EPS<3*cost
    def aligned(n):
        z = i-int(m["time"][i])//60%n
        return s*(m["close"][z-1]-m["open"][z-n])>0
    weak = not (aligned(5) and aligned(15 if s==1 else 30))
    delta = np.diff(m["close"][i-61:i])
    def signed(n):
        length = sum(abs(delta[-n:]))
        return s*(m["close"][i-1]-m["close"][i-1-n])/length if length>EPS else 0.
    score = sum(map(int,(s*(m["close"][i-1]-m["open"][i-1])>0,
                         signed(10)+EPS>=.20,aligned(15),aligned(30))))
    turns = sum(x*y<0 for x,y in zip(delta[-30:-1],delta[-29:]))
    adverse = bool(noisy or signed(60)<=-.20+EPS or tr[-1]+EPS>=2.4*atr
                   or (turns>=10 and abs(signed(30))<=.20+EPS))
    return weak,noisy,score,adverse


def adjustment(name,features,basis,peak):
    weak,noisy,score,adverse = features
    loss = basis<=.96*peak+EPS
    original = .5**sum(map(int,(weak,noisy,loss)))
    mode = name[len(PARENT[name]):] or "original"
    restore = bool(mode=="R" and weak and not noisy and not loss and not adverse and score>=3)
    if restore:
        factor = .75
    elif mode=="U":
        factor = .75*original
    elif mode in ("Q","R"):
        factor = original*(.5 if adverse or score<=1 else .75 if score==2 else 1.)
    else:
        factor = original
    return 4*factor,factor,original,score,adverse,restore,mode


def verify_quality(model,m,data):
    """Verify possible decisions, including proposals that might never fill."""
    _,plans,info = data["U04"]
    checks = 0
    for i in plans:
        ctx = info[int(m["time"][i])]
        for side in (1,-1):
            for cost in (.49,.86):
                market_state = market(m,i,side,cost)
                for basis in (1000.,960.,960.01):
                    for name in PARENT:
                        _,f,b,q,bad,restored,_ = adjustment(name,market_state,basis,1000.)
                        actual = model.size(name,ctx,side,cost,basis,1000.)
                        require(actual==(q,bad,b,f,restored),"Changed quality or reduction")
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
    m,data = series
    decisions,attempts = {},{}
    class Observed(gap.Observe,model.Book):
        def entry_guard(self,minute,plan,bid,ask):
            reject = features[minute][0] or reasons[minute,parent]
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
        require(t["parent"]==parent and all(t[k]==v[k] for k in fields),"Changed fill")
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
    require(b.name=="G15D4" and b.variant==parent and b.model==name,"Account mapping")
    audit = orders(b,m,data["U04"][1],name,decisions)
    require(r["trimmed"]==audit["lowered"] and r["restored"]==audit["restored"],
            "Mismatched size adjustments")
    audit["earlier_fills"] = len(earlier.ledger)
    counts = Counter(attempts.values())
    audit.update(proposals=len(attempts),atr_rejects=counts["atr_cost"],
                 volatility_rejects=counts["condition"],size_decisions=len(decisions),
                 **{k:counts[k] for k in VETO})
    return b.snapshots.values(),len(b.ledger),audit


def orders(book,m,plans,name,decisions):
    require(book.limit==4. and book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
            "Unexpected risk settings")
    cash = peak = 1000.
    streak = cursor = constrained = 0
    allowed = set()
    by_open = {t["opened"]:t for t in book.ledger}
    counts = Counter()
    caps = Counter()
    changes = Counter()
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
        require(book.wants_trail(minute) and t["trail_eligible"],"Missing trailing eligibility")
        allowed.add(minute)
        result = adjustment(name,market(m,i,at.side),basis,peak)
        ceiling,factor,original,score,adverse,restored,mode = result
        require(result==decisions[minute] and
                (t["original_factor"],t["quality"],t["adverse"],t["restored"],t["sizing_mode"])==result[2:],
                "Earlier prices or account state disagree with submitted quality")
        require((not restored or (original==.5 and ceiling==3. and basis>.96*peak+EPS)) and
                (restored or factor<=original),"Improper increase")
        changes["cut" if factor<original else "raised" if factor>original else "same"] += 1
        require(abs(t["ceiling"]-ceiling)<EPS and abs(t["factor"]-factor)<EPS
                and 0<ceiling<=4 and 0<factor<=1,"Out of bounds order")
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
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=caps[2.],cap_4=caps[4.],
                cap_above_4=sum(n for c,n in caps.items() if c>4),uncapped=0,
                lowered=changes["cut"],restored=changes["raised"],unchanged=changes["same"],
                above_four=sum(t["gross_at_order"]>4+EPS for t in book.ledger),
                full=counts[1.],half=counts[.5],quarter=counts[.25],eighth=counts[.125],
                drives=sum(t["branch"]=="drive" for t in book.ledger))


def main():
    import m1_qualitysize as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==len(set(codes))==12 and {c.split("-")[0]for c in codes}==set(PARENT),"Unexpected panel")
    bars = gap.load_extension()[0]
    study = gap.engine(bars,gap.EXT_END)
    ref,series = previous.prepare(study),model.prepare(study)
    prefix = prior_only(model,bars,series)
    m,data = series
    plans = data["U04"][1]
    require(plans==ref[1]["U04"][1],"Different signals")
    features = {int(m["time"][i]):inputs(m,i,p.side) for i,p in plans.items()}
    reasons = vetoes(previous,series)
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
            rows.append(dict(**row,**audit))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],
              row["nonpositive"],audit["above_four"],audit["trail_updates"],flush=True)
    reconcile(rows)
    require(len(rows)==36 and len(examples)==108,"Incomplete panel")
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
    out = ["# Quality sizing and sudden price gaps","",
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
            "## Entry checks","",
            "| Strategy | Proposals | ATR | Volatility | Trend | Range | Reversal |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        out.append(f'| {c} | {r["proposals"]} | {r["atr_rejects"]} | {r["volatility_rejects"]} | '
                   f'{r["trend_veto"]} | {r["range_veto"]} | {r["turn_veto"]} |')
    out += ["","The table counts the first applicable rejection. Other execution and portfolio checks "
            "can still block an order. We compared both trade directions on every candidate minute "
            "with a separate reconstruction from completed M1 candles. We also removed all prices "
            "from July onward and reran all twelve accounts. Earlier proposals, filter inputs, fills "
            "and trailing stop changes matched the full archive.","",
            "## Size limits and trailing stops","",
            "| Strategy | Reduced | Unchanged | Restored | Cap constrained | Trades tightened | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        require(r["lowered"]+r["unchanged"]+r["restored"]==r["trades"],"Scale counts")
        out.append(f'| {c} | {r["lowered"]} | {r["unchanged"]} | {r["restored"]} | '
                   f'{r["cap_reductions"]} | {r["trailed_tickets"]} | {r["trail_updates"]} |')
    out += ["","The first three counts compare the factor applied on each fill with the parent "
            "rule at the same account state. The actual parent replay can take different trades. "
            "A restored order raises the ceiling from 2× to 3× after a confirmation cut alone. "
            "A cap constrains size when it reduces the risk-based quantity before lot rounding.","",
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
            "We reconstructed confirmation, volatility and account reductions from completed "
            "candles and the pre-order account. We checked proposals, initial brackets, daily and "
            "combined risk, order sizes, open quantities and individual stop changes. Three control "
            "ledgers and nine control gap tests matched the earlier entry study.","",
            "These hypothetical losses measure sensitivity to a jump at the observed exposures. "
            "They do not estimate event probabilities, realized drawdown or broker liquidation. "
            "A larger jump, a wider spread or a delayed exit could increase losses.","",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "","Reproduce with the private archives and `scripts/research/m1_qualitysize_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
