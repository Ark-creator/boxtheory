"""Entry veto, position size, stop and jump checks on saved 2026 MT5 candles."""
from collections import Counter
from pathlib import Path
import csv
import sys


if __name__=="__main__":
    def offline(event,args):
        if event=="socket.connect" or (event=="import" and args[0].split(".")[0]=="MetaTrader5"):
            raise RuntimeError("Offline archive only")
    sys.addaudithook(offline)

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_g15exit as previous
from m1_lab import JULY
from m1_g15exit_gaps import EPS,budget,decision,gap,inputs,orders,require,summarize

REFERENCE = ("G15D4","GJ4")
CASES = ("E01","E02","E03","E04","E05")


def reconcile(rows):
    checks = {(r["code"],float(r["jump_pct"])):r for r in previous.read("gaps/summary")
              if r["code"].split("-")[0] in REFERENCE}
    require(len(checks)==6,"Incomplete archive")
    for row in rows:
        if row["code"].split("-")[0] in REFERENCE:
            archived = checks.pop((row["code"],row["jump_pct"]))
            for key,value in archived.items():
                expected = value if key in ("code","trailing_branch") else float(value)
                require(row[key]==expected,f"Changed {row['code']} {key}")
    require(not checks,"Missing controls")


def prior_only(model,bars,series):
    """Rebuild every time frame without July onward prices."""
    prefix = model.prepare(gap.engine(bars,JULY))
    m,data = series
    _,plans,meta = data["U04"]
    _,earlier,context = prefix[1]["U04"]
    require(len(prefix[0]) and prefix[0]["time"][-1]<JULY and
            earlier=={i:p for i,p in plans.items() if m["time"][i]<JULY},
            "Different earlier proposals")
    for i in earlier:
        minute = int(m["time"][i])
        require(context[minute]==meta[minute],"Future prices changed a decision input")
    print(len(earlier),"earlier signals and contexts matched",flush=True)
    return prefix


MASK = {"G15D4":(),"GJ4":(),"E01":(0,),"E02":(1,),"E03":(2,),
        "E04":(0,1,2),"E05":(0,1,2)}
VETO = ("trend_veto","range_veto","turn_veto")


def earlier_prices(m,i,ctx):
    """Rebuild all veto inputs. The decision minute's open and range are excluded."""
    require(i>=61 and m["time"][i]-m["time"][i-61]==3660,"Non-contiguous M1 history")
    close = m["close"][i-61:i]
    delta = np.diff(close)
    def ratio(moves):
        length = sum(abs(moves))
        return sum(moves)/length if length>0 else 0.
    hour = ratio(delta)
    fast = ratio(delta[-10:])
    earlier = ratio(delta[-30:-10])
    net = ratio(delta[-30:])
    turns = sum(a*b<0 for a,b in zip(delta[-30:-1],delta[-29:]))
    def direction(n):
        end = i-int(m["time"][i])//60%n
        return int(np.sign(m["close"][end-1]-m["open"][end-n]))
    low = min(m["low"][i-31:i-1])
    high = max(m["high"][i-31:i-1])
    last = close[-1]
    body = last-m["open"][i-1]
    bottom,top = m["low"][i-2],m["high"][i-2]
    m15,m30 = direction(15),direction(30)
    require((ctx.floor30,ctx.roof30,ctx.last_close,ctx.body,ctx.prior_high,ctx.prior_low)
            ==(low,high,last,body,top,bottom) and (m15,m30,turns)==(ctx.m15,ctx.m30,ctx.turns)
            and max(abs(ctx.hour-hour),abs(ctx.fast-fast),abs(ctx.earlier-earlier),
                    abs(ctx.efficiency-net))<EPS,"Signal uses different closed candles")
    # Express opposition and close location in the proposed side's direction.
    def flags(s):
        against = s*hour<=-.20+EPS and m15==m30==-s
        far = high if s==1 else low
        # Integer cents preserve equality on the midpoint of the original quotes.
        offset = 2*round(last*100)-round(high*100)-round(low*100)
        inside = (turns>=10 and abs(net)<=.20+EPS and s*offset>0
                  and s*(last-far)<=0)
        flipped = fast*earlier<0 and min(abs(fast),abs(earlier))+EPS>=.20
        resolved = s*fast>0 and s*body>0 and s*(last-(top if s==1 else bottom))>0
        return against,inside,flipped and not resolved
    return flags


def vetoes(model,series):
    m,data = series
    _,plans,info = data["U04"]
    expected = {}
    for i,p in plans.items():
        minute = int(m["time"][i])
        ctx = info[minute]
        flags = earlier_prices(m,i,ctx)
        for side in (1,-1):
            tests = flags(side)
            labels = tuple(tag for tag,active in zip(VETO,tests) if active)
            require(labels==model.tags(ctx,side),"Different signal labels")
            for name,mask in MASK.items():
                first = next((VETO[k] for k in mask if tests[k]),None)
                require(model.veto(name,ctx,side)==first,"Entry veto priority")
                if side==p.side:
                    expected[minute,name] = first
    print(len(plans),"closed-bar signals checked on both sides",flush=True)
    return expected


def inspect(model,series,reference,code,features,prefix,reasons):
    a,z = gap.EXT_START,gap.EXT_END
    name = code.split("-")[0]
    if name in REFERENCE:
        base,plain = previous.run(*reference,code,a,z)
    else:
        base,plain = model.run(*series,code,a,z)
    parent = "GJ4" if name in ("GJ4","E05") else "G15D4"
    m,data = series
    decisions,attempts = {},{}
    class Observed(gap.Observe,model.Book):
        def entry_guard(self,minute,plan,bid,ask):
            reject = features[minute][0] or reasons[minute,name]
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
                cap,factor = decision(parent,features[minute],basis,self.closed_peak)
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
    # Both exit variants keep the same audited 4x G15D4 size schedule.
    audit = orders(b,m,data["U04"][1],parent,decisions)
    audit["earlier_fills"] = len(earlier.ledger)
    counts = Counter(attempts.values())
    audit.update(proposals=len(attempts),atr_rejects=counts["atr_cost"],
                 volatility_rejects=counts["condition"],size_decisions=len(decisions),
                 **{k:counts[k] for k in VETO})
    return b.snapshots.values(),len(b.ledger),audit


def main():
    import m1_entryguard as model
    folder = model.DOC/"gaps"
    codes = model.panel()
    require(len(codes)==len(set(codes))==7 and {c.split("-")[0]for c in codes}==set(REFERENCE+CASES),"Unexpected panel")
    bars = gap.load_extension()[0]
    study = gap.engine(bars,gap.EXT_END)
    ref,series = previous.prepare(study),model.prepare(study)
    prefix = prior_only(model,bars,series)
    m,data = series
    plans = data["U04"][1]
    require(plans==ref[1]["U04"][1],"Different signals")
    features = {int(m["time"][i]):inputs(m,i,p.side) for i,p in plans.items()}
    reasons = vetoes(model,series)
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
    out = ["# Entry filters and exposure to sudden price gaps","",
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
            "from July onward and reran all seven accounts. Earlier proposals, filter inputs, fills "
            "and trailing stop changes matched the full archive.","",
            "## Size limits and trailing stops","",
            "| Strategy | Full risk | Half | Quarter | Eighth | Trades allowed to trail | Trades tightened | Stop changes |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        r = idx[c,2.]
        out.append(f'| {c} | {r["full"]} | {r["half"]} | {r["quarter"]} | {r["eighth"]} | '
                   f'{r["eligible_tickets"]} | {r["trailed_tickets"]} | {r["trail_updates"]} |')
    out += ["","Each risk fraction scales the normal ticket budget and gross ceiling together. "
            "Full risk means no additional reduction under G15D4. The underlying budget still "
            "varies with signal quality and previous losses.","",
            "At submission the gross multiple divides total ask value including the new order by "
            "the smaller of equity and balance. While held it divides current bid value by net "
            "liquidation equity. Changes in price and costs can lift it above the original cap.","",
            "GJ4 and E05 keep the original stop on sustained directional moves outside shocks. "
            "All other models permit trailing on every entry. "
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
            "combined risk, order sizes, open quantities and individual stop changes. Two control "
            "ledgers and six control gap tests matched the earlier exit study.","",
            "These hypothetical losses measure sensitivity to a jump at the observed exposures. "
            "They do not estimate event probabilities, realized drawdown or broker liquidation. "
            "A larger jump, a wider spread or a delayed exit could increase losses.","",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "","Reproduce with the private archives and `scripts/research/m1_entryguard_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
