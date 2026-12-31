"""Check closed patterns, entries, position size and gap exposure on offline MT5 candles."""
from collections import Counter
import csv
from math import floor
from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_j18size as prior
import m1_j18size_gaps as old
from m1_j18size_gaps import EPS,bracket,check_stops,gap,require,summarize,verify_branch

REF = ("J18-P35","F48-P35","A120-P35","F120-P35")
TEST = ("C04-P35","T48-P35","T120-P35")


def controls(rows):
    refs = {(r["code"],float(r["jump_pct"])):r for r in prior.read("gaps/summary") if r["code"] in REF}
    require(len(refs)==12,"Incomplete archived comparison")
    for r in rows:
        if r["code"] in REF:
            ref = refs.pop((r["code"],r["jump_pct"]))
            for key,value in ref.items():
                require(r[key]==(value if key in ("code","trailing_branch") else float(value)),
                        f'Changed {r["code"]} control at {key}')
    require(not refs,"Missing reference results")


def inspect(model,series,reference,code):
    a,z = gap.EXT_START,gap.EXT_END
    if code in REF:
        base,plain = prior.run(*reference,code,a,z)
    else:
        base,plain = model.run(*series,code,a,z)
    m,data = series
    size_rule = prior.chosen()
    decisions = {}
    class Observed(gap.Observe,model.Book):
        def decision(self,minute,side,cost,basis,peak):
            result = super().decision(minute,side,cost,basis,peak)
            if code in TEST:
                i = int(m["time"].searchsorted(minute))
                require(abs(cost-.49)<EPS and result==choose(m,i,side,self.rule,MAX[code],basis,peak),
                        "Submitted pattern or gross limit mismatch")
            return result

        def sizing(self,minute,side,quote,ask,spread,stop,basis,positions):
            pct = super().sizing(minute,side,quote,ask,spread,stop,basis,positions)
            if basis>0 and (code=="A120-P35" or code in TEST):
                i = int(m["time"].searchsorted(minute))
                ctx = self.info[minute]
                if code in REF:
                    at = SimpleNamespace(minute=minute,side=side)
                    features = dict(efficiency=ctx.efficiency,fast=ctx.fast,entry_atr=ctx.atr,
                                    ratio=ctx.ratio,last_tr=ctx.last_tr)
                    cap = old.limit(m,i,features,at,basis,self.closed_peak,size_rule,12.)
                else:
                    cap = verify_limit(self,m,i,side,minute,code,basis)
                tier = (.5 if self.streak>=2 else .75 if self.streak else
                        2. if minute in self.strong else 1.)*1.75
                if ctx.kind=="pullback" and ctx.atr+EPS<8*.22:
                    tier *= .5
                unit = abs(quote+side*.1-stop)+.17
                headroom = max(0.,cap*basis/ask-sum(p.lots for p in positions))
                require(abs(pct-min(tier,100*headroom*unit/basis))<EPS and
                        decisions.setdefault(minute,cap)==cap,"Decision differs from closed prices")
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
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    plans = data["U04"][1]
    if code in REF:
        audit = old.orders(b,m,plans,code)
    else:
        require(b.rule==model.chosen(),"Changed selection")
        audit = orders(b,m,plans,code,decisions)
    audit["adaptive_decisions"] = len(decisions)
    audit["above_four"] = sum(t["gross_at_order"]>4+EPS for t in b.ledger)
    return b.snapshots.values(),len(b.ledger),audit


def main():
    import m1_j18turn as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==7 and set(codes)==set(REF+TEST),"Unexpected comparison")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    ref,series = prior.prepare(study),model.prepare(study)
    verify_patterns(model,series)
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
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],
              audit,flush=True)
    controls(rows)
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


def verify_patterns(model,series):
    """Check all precomputed contexts, including proposals subsequently skipped."""
    m,data = series
    _,plans,meta = data["U04"]
    rule = model.chosen()
    for i in plans:
        t = int(m["time"][i])
        ctx = meta[t]
        require(ctx.minute==t and i>=75 and t-int(m["time"][i-75])==4500,"Clock mismatch")
        for s in (1,-1):
            atr,ratio,caution,pattern = signal(m,i,s,rule)
            require(atr==ctx.atr and abs(ratio-ctx.ratio)<EPS,"ATR mismatch")
            # The 4x control also records eligible patterns when no increase is allowed.
            for maximum in (4.,4.8,12.):
                expected = (2.,"protect") if caution else (maximum,pattern) if pattern else (4.,"normal")
                require(model.setting(rule,maximum,ctx,s,.49,1000.,1000.)==expected,
                        "Pattern decision differs from preceding M1 prices")
                require(model.setting(rule,maximum,ctx,s,.49,960.,1000.)==(2.,"protect"),
                        "Peak loss protection boundary")
    print("Pattern contexts checked in both directions",len(plans),flush=True)


def signal(m,i,s,rule):
    """Use signed price levels so a short setup can be verified as a mirrored buy."""
    require(i>=75 and m["time"][i]-m["time"][i-75]==4500,"History gap")
    tr = [max(m["high"][k],m["close"][k-1])-min(m["low"][k],m["close"][k-1])
          for k in range(i-74,i)]
    atr = round(sum(tr[-14:])/14,8)
    ratio = atr/(sum(tr[:60])/60)
    high = s*m["high" if s==1 else "low"][i-15:i]
    low = s*m["low" if s==1 else "high"][i-15:i]
    hi,lo = max(high[-3:]),min(low[-3:])
    close = s*m["close"][i-1]
    where = (close-lo)/(hi-lo) if hi-lo>EPS else .5
    start = i-int(m["time"][i])//60%5
    agrees = s*(m["close"][start-1]-m["open"][start-5])>EPS
    reversal = (rule.mode in ("turn","both") and lo<=min(low[:-3])+EPS and
                close>min(low[:-3])+EPS)
    breakout = rule.mode in ("break","both") and close>max(high[:-3])+EPS and agrees
    spike = max(tr[-6:-1])+EPS>=2.4*atr and close>high[-2]+EPS
    ready = (atr+EPS>=rule.minimum*.49 and close>s*m["open"][i-1]+EPS and
             where+EPS>=rule.location)
    active = "spike" if spike else "turn" if reversal else "break" if breakout else None
    caution = (atr+EPS<1.5*.49 or ratio>1.5+EPS or tr[-1]+EPS>=2.4*atr)
    return atr,ratio,caution,active if ready else None


def choose(m,i,s,rule,maximum,basis,peak):
    atr,ratio,reduce,pattern = signal(m,i,s,rule)
    if basis<=.96*peak+EPS or reduce:
        return 2.,"protect"
    if pattern:
        return maximum,pattern
    return 4.,"normal"


def verify_limit(book,m,i,side,minute,code,basis):
    maximum = MAX[code]
    require(book.limit==maximum,"Unexpected maximum")
    rule = book.rule
    cap,label = choose(m,i,side,rule,maximum,basis,book.closed_peak)
    return cap


MAX = {"C04-P35":4.,"T48-P35":4.8,"T120-P35":12.}


def orders(book,m,plans,code,decisions):
    require(book.profile.ticket==3.5 and book.profile.book==book.profile.daily==4,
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
        verify_branch(m,i,t,basis,peak)
        trail = t["branch"]!="drive"
        if trail:
            allowed.add(minute)
        require(book.wants_trail(minute)==t["trail_eligible"]==trail,"Changed trailing stop policy")
        ceiling,label = choose(m,i,at.side,book.rule,MAX[code],basis,peak)
        require(t["pattern"]==label and t["factor"]==1. and t["ceiling"]==ceiling==decisions[minute],
                "Gross limit or ticket budget altered")
        counts[label] += 1
        caps[ceiling] += 1
        tier = (.5 if streak>=2 else .75 if streak else 2. if t["strong"] else 1.)*1.75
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
    # The variable cap was verified above. Use only the old stop logic here.
    proxy = SimpleNamespace(ledger=book.ledger,hybrid=None,policy_rule=book.policy_rule,
                            wants_trail=allowed.__contains__,moves=book.moves,limit=None,
                            snapshots=book.snapshots,trail_updates=book.trail_updates)
    audit = check_stops(proxy,m)
    audit["trailing_branch"] = "swing, shock and mixed"
    return dict(**audit,peak_gross=round(max(t["gross_at_order"] for t in book.ledger),8),
                cap_reductions=constrained,cap_2=caps[2.],cap_4=caps[4.],
                cap_above_4=caps[4.8]+caps[12.],uncapped=0,protect=counts["protect"],
                normal=counts["normal"],spike=counts["spike"],turn=counts["turn"],
                breakout=counts["break"])


def report(codes,rows):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# J18 reversal and breakout study | Sudden price gaps","",
           "We tested each strategy by moving the price against all open trades at once. Each "
           "percentage below is the largest immediate loss divided by equity just before the move. "
           "The study threshold for a 2% price jump is 10% of equity.","",
           "| Strategy | Trades | Peak at order | Peak while held | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (idx[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["peak_gross"]:.2f}× | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    out += ["","Warnings count minute opens when stressed equity reaches or falls below 20% of "
            "held margin, including nonpositive marks. Consecutive minutes can involve the same trades.",
            "",
            "## How often the ceiling rose","",
            "| Strategy | 2× cap | 4× cap | Higher cap | Actual exposure over 4× | Orders constrained by cap | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for c in TEST:
        r = idx[c,2.]
        require(r["cap_2"]+r["cap_4"]+r["cap_above_4"]==r["trades"],"Uncounted cap")
        out.append(f'| {c} | {r["cap_2"]} | {r["cap_4"]} | {r["cap_above_4"]} | {r["above_four"]} | '
                   f'{r["cap_reductions"]} of {r["trades"]} | {r["trail_updates"]} |')
    out += ["","C04 can reduce the limit to 2× and otherwise allows 4×. T48 and T120 can also "
            "raise that ceiling to 4.8× and 12× respectively. The first three counts reflect the "
            "ceiling on each fill. A limit constrains an order if it reduces the risk-based quantity "
            "before rounding down to 0.01 lots.",
            "",
            "At submission, exposure divides the ask value of all open lots including the new order "
            "by the smaller of balance and equity. The held multiple divides current bid value by net "
            "liquidation equity. Prices and costs can lift that multiple after entry.",
            "",
            "## Decision checks","",
            "| Strategy | Reduced | Ordinary | Spike | Reversal | Breakout |",
            "|---|---:|---:|---:|---:|---:|"]
    for c in TEST:
        r = idx[c,2.]
        require(sum(r[k] for k in ("protect","normal","spike","turn","breakout"))==r["trades"],
                "Missing pattern labels")
        out.append(f'| {c} | {r["protect"]} | {r["normal"]} | {r["spike"]} | {r["turn"]} | {r["breakout"]} |')
    out += ["","Counts show the decision saved for each fill. A risk reduction takes priority over "
            "any pattern. C04 records matching patterns while keeping the ordinary ceiling. "
            "We reconstructed the decision on both sides at each proposed entry from earlier "
            "candles, including the 4% drawdown boundary. Each fill also received a separate "
            "check using its account balance, marked equity and actual prior holdings.",
            "",
            "## Method and checks","",
            "The base candle replay covers 231 MT5 sessions from February 2 to December 22, 2026. "
            "Each account starts with $1,000 and uses 1:500 modeled leverage. After opening fills, "
            "stop changes and exits, before the minute’s high and low, we record the entire open "
            "portfolio. Each shock starts with a separate copy. The bid jumps down for buys or up "
            "for sells, rounded outward to cents. The ask stays $0.22 higher. We mark each ticket "
            "at the executable side, including $0.10 adverse movement per fill and a $0.07 round-trip "
            "fee per ounce in both equity marks. We assume no fill at a skipped stop price.",
            "",
            "We reconstructed closed-bar decisions, pre-order exposure and lot sizing. We checked "
            "initial brackets, live quantities, daily limits and trailing stops. The four reference "
            "ledgers and all twelve reference gap checks matched the earlier sizing study.",
            "",
            "The results measure sensitivity to the tested jumps. They do not estimate realized "
            "drawdown, event probabilities or broker liquidation outcomes. Wider spreads, delayed "
            "execution and larger jumps could cause larger losses.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_j18turn_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
