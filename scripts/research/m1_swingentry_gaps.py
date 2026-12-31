"""Offline timing-filter verification and minute-by-minute adverse jumps for swing entries."""
import csv
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_hybrid as hybrid
import m1_swingentry as model
from m1_hybrid_gaps import check_stops,gap,summarize
from m1_lab import require


def compare_replay(row,book,original,older):
    """Require exact fills and settlement on the independently filtered parent engine."""
    keys = ("sessions","trades","balance","net","dd_pct","buys","sells","peak_gross",
            "peak_book","peak_risk","peak_margin_pct","peak_open","cost_usd")
    require(row["sessions"]==231 and all(row[k]==original[k] for k in keys),"Replay divergence")
    require(book.moves==older.moves and len(book.ledger)==len(older.ledger),"Execution count")
    for new,old in zip(book.ledger,older.ledger):
        require(all(new[k]==v for k,v in old.items()),"Original fill, cost or stop changed")


def inspect(series,reference,code):
    name,tier = code.split("-")
    expected = "H01D2" if name.startswith("W") else name
    old,original = hybrid.run(*reference,expected+"-"+tier,gap.EXT_START,gap.EXT_END)

    class Observed(gap.Observe,model.Book):
        pass

    row,b = model.run(*series,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    compare_replay(row,b,old,original)
    m = series[0]
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[at.bid for at in b.snapshots.values()]),
            "M1 snapshots do not match broker opens")
    audit = check_stops(b,m)
    require(b.limit==6. and row["peak_gross"]<=6.+gap.EPS,"Missing exposure cap")
    if expected=="H01D2":
        require(not b.moves and not audit["eligible_tickets"] and
                all(t["branch"]=="swing" and t["sl"]==t["original_sl"] for t in b.ledger),
                "Unexpected trend or moving stop")
        audit["trailing_branch"] = "none"
    return b.snapshots.values(),row["trades"],audit


def check_controls(rows):
    controls = {(r["code"],float(r["jump_pct"])):r for r in hybrid.read("gaps/summary")
                if r["code"].startswith("H01-")}
    require(len(controls)==9,"Missing reference")
    for r in rows:
        if r["code"].startswith("H01-"):
            old = controls.pop((r["code"],r["jump_pct"]))
            require(r["trailing_branch"]==old["trailing_branch"] and
                    all(r[k]==float(x) for k,x in old.items() if k not in ("code","trailing_branch")),
                    "H01 control mismatch")
    require(not controls,"Missing H01 results")


def independent_filter(parent,selected):
    """Reconstruct the frozen rule from raw candles before feeding signals to H01D2."""
    from math import floor
    rule,_ = model.unpack(selected+"-P20")
    require(rule.mode in ("veto","close","room") and rule.chase in (1.,1.75)
            and rule.cost in (.10,.16),"Unplanned filter")
    m,base = parent
    args,signals,meta = base["U04"]
    hot = args[2]
    accepted = {}
    eps = 1.e-7
    for i,p in signals.items():
        require(i>=15 and m["time"][i]-m["time"][i-15]==900,"Incomplete price history")
        t = int(m["time"][i])
        # Express either side as an upward trade. Only the decision bid and
        # ask are available from the current bar. All pattern bars are closed.
        side = p.side
        upper = side*m["high" if side>0 else "low"][i-15:i]
        lower = side*m["low" if side>0 else "high"][i-15:i]
        resistance,support = max(upper[:-3]),min(lower[:-3])
        last = side*m["close"][i-1]
        if max(upper[-3:])>resistance+eps and last<=resistance+eps:
            continue
        atr = round(sum(max(m["high"][j],m["close"][j-1])-
                        min(m["low"][j],m["close"][j-1]) for j in range(i-14,i))/14,8)
        require(atr==p.atr,"Plan ATR differs from completed true ranges")
        reversal = min(lower[-3:])<support-eps and last>=support-eps
        if not reversal:
            if rule.mode=="close" and (last<=side*m["open"][i-1]+eps or
                    upper[-1]-last>.30*(upper[-1]-lower[-1])+eps):
                continue
            if rule.mode=="room" and resistance-last<.50*atr-eps:
                continue
        if last-side*m["close"][i-4]>rule.chase*atr+eps:
            continue
        # Existing E06 hot-candle adjustment precedes the W decision, so the
        # distance uses the widened, cent-rounded stop at the submission quote.
        stop = floor(100*(side*p.stop-(.15*atr if t in hot else 0.))+1.e-9)/100
        quote = side*m["open"][i]+(.22 if side>0 else 0.)
        if .49>abs(quote-stop)*rule.cost+eps:
            continue
        accepted[i] = p
    return m,{"U04":(args,accepted,meta)}


def main():
    out = model.DOC/"gaps"
    selected = model.chosen()
    names = ("H01","H01D2",selected)
    codes = [name+"-"+profile for profile in hybrid.TIERS for name in names]
    require(len(set(codes))==9 and set(codes)==set(model.panel()),"Unexpected panel")
    study = gap.engine(gap.load_extension()[0],gap.EXT_END)
    series = model.prepare(study)
    parent = hybrid.prepare(study)
    filtered = independent_filter(parent,selected)
    rows,examples,incidents = [],[],[]
    for code in codes:
        ref = filtered if code.startswith("W") else parent
        views,trades,audit = inspect(series,ref,code)
        previous = None
        for bps in gap.BPS:
            row,details,flags = summarize(code,bps,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            if previous:
                require(all(row[k]>=previous[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Decreasing gap severity")
            rows.append(dict(**row,**audit))
            examples.extend(details)
            incidents.extend(flags)
            previous = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],
              row["nonpositive"],audit,flush=True)
    check_controls(rows)
    require(len(rows)==27 and len(examples)==81,"Missing scenarios")
    out.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(items[0]) if items else [k for k in examples[0] if k!="measure"]
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            writer.writerows(items)
    (out/"GAPS.md").write_text(report(codes,rows,selected),encoding="utf8")


def report(codes,rows,selected):
    index = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# Swing entry timing | Sudden price gaps","",
           f"We compared the H01 hybrid, its swing-only branch H01D2 and the selected entry filter {selected}. "
           "Each account started at $1,000 over 231 archived MT5 sessions from February 2 to December 22, 2026. "
           "We applied one adverse jump at a time to all positions held just after a minute opened. "
           "Percentages show the largest immediate loss relative to equity just before the jump.",
           "",
           "| Strategy | Trades | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a,b,d = (index[c,q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["held_minutes"]:,} | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["margin_warning"]} | {d["nonpositive"]} |')
    x = index[selected+"-P40",2.]
    out += ["",f'For {x["code"]}, a 2% jump would have crossed every open stop at '
            f'{x["crossed_all"]:,} of {x["held_minutes"]:,} exposed minute opens. '
            "Orders can fill beyond the stop if the price jumps past it.",
            "",
            "The 6× cap limits combined position value at submission. Peak exposure divides current bid value "
            "by live net liquidation equity. Price moves and costs can lift this ratio above six after entry. "
            "Warnings count minute opens when stressed equity reaches or falls below 20% of held margin, "
            "including nonpositive marks. Consecutive observations can involve the same trades.",
            "",
            "## Method and checks","",
            "We recorded every open ticket after opening fills, exits and any stop updates, before "
            "the high and low. The bid jumps down for buys or up for sells, rounded outward to cents. "
            "The ask stays $0.22 higher. Equity marks use the executable side with $0.10 adverse "
            "movement per fill and a $0.07 round-trip fee per ounce. Both equity marks include costs. "
            "Margin uses entry quotes at 1:500.",
            "",
            f"We reconstructed {selected} from pre-entry information and replayed the filtered signals in the "
            "earlier H01D2 engine. Fills, costs, lots, brackets, risk limits and equity drawdown matched. "
            "Both swing-only models retained their original stops. The H01 reference trailed only eligible trend "
            "trades, and all nine H01 gap tests matched the earlier results.",
            "",
            "Each jump starts from a fresh copy of the historical holdings. These isolated shocks measure "
            "sensitivity. They do not estimate realized drawdown, event probabilities or broker liquidation "
            "outcomes. Larger gaps, wider spreads and delays remain possible.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_swingentry_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
