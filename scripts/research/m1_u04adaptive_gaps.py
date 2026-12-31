"""Independent adverse M1 shocks on U04 and the frozen selection. Offline only."""
import csv
from math import floor
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import m1_exposure4 as control
from m1_exposure4_gaps import gap,summarize
from m1_lab import require


def stop_audit(book,m):
    """Verify each live stop, including the change on the same bar as an intrabar exit."""
    by_open = {t["opened"]:t for t in book.ledger}
    last = {o:t["original_sl"] for o,t in by_open.items()}
    moves = {(v["opened"],v["moved"]):v for v in book.moves}
    rule = book.policy_rule
    updates = tightened = 0
    for minute,at in book.snapshots.items():
        side = at.side
        mark = at.bid if side==1 else at.ask
        any_tighter = False
        for p in at.holdings:
            t = by_open[p.opened]
            require(t["side"]==at.side and t["entry"]==p.entry and
                    at.side*(mark-p.stop)>0 and at.side*(t["tp"]-mark)>0,
                    "Invalid live bracket")
            prev = last[p.opened]
            expected = prev
            if (rule and minute>p.opened and
                    side*(mark-p.entry)+gap.EPS>=rule.trigger*abs(p.entry-t["original_sl"])):
                # Recompute ATR independently from the 14 prior candles and preceding close.
                i = int(m["time"].searchsorted(minute))
                require(i>=15 and minute-m["time"][i-15]==900,"Missing closed history")
                atr = round(sum(max(m["high"][k],m["close"][k-1])-
                                min(m["low"][k],m["close"][k-1]) for k in range(i-14,i))/14,8)
                candidate = side*floor(100*(side*mark-rule.distance*atr)+1.e-9)/100
                if (side*(candidate-prev)>gap.EPS and side*(candidate-p.entry)>=at.slip+at.fee-gap.EPS
                        and min(side*(mark-candidate),side*(t["tp"]-mark))>=.20-gap.EPS):
                    expected = candidate
            require(p.stop==expected,"Unexpected stop at minute open")
            if prev!=p.stop:
                require(minute>p.opened and at.side*(p.stop-prev)>0,"Stop loosened or changed on entry")
                move = moves.pop((gap.stamp(p.opened),gap.stamp(minute)))
                require((move["old"],move["new"],move["atr"],move["price"])==(prev,p.stop,atr,mark),
                        "Trail record mismatch")
                updates += 1
            any_tighter |= p.stop!=t["original_sl"]
            last[p.opened] = p.stop
        tightened += int(any_tighter)
    require(not moves and updates==book.trail_updates and all(last[o]==t["sl"] for o,t in by_open.items()),
            "Stop history differs from the ledger")
    return dict(trail_updates=updates,tighter_minutes=tightened)


def inspect(study,m,data,code):
    baseline,original = study.run(m,data,code,gap.EXT_START,gap.EXT_END)

    class Observed(gap.Observe,type(original)):
        pass

    checked,b = study.run(m,data,code,gap.EXT_START,gap.EXT_END,book_type=Observed)
    require(len(b.ledger)>0 and baseline["sessions"]==231 and
            checked==baseline and original.ledger==b.ledger,"Changed executions")
    gap.verify(b.ledger,b.snapshots,b.exit_index)
    times = np.array(list(b.snapshots))
    ix = np.searchsorted(m["time"],times)
    require(np.all(np.diff(times)>0) and np.array_equal(m["time"][ix],times)
            and np.array_equal(m["open"][ix],[x.bid for x in b.snapshots.values()]),
            "Snapshot mismatch with archived candle opens")
    return b.snapshots.values(),len(b.ledger),stop_audit(b,m)


def verify_controls(rows):
    keep = {"U04-P20","U04-P35","U04-P40"}
    old = {(r["code"],float(r["jump_pct"])):r for r in control.read("gaps/summary") if r["code"] in keep}
    require(len(old)==9,"Missing U04 reference")
    for r in rows:
        if r["code"] in keep:
            ref = old.pop((r["code"],r["jump_pct"]))
            require(all(r[k]==float(x) for k,x in ref.items() if k!="code"),"Original U04 changed")
    require(not old,"Missing U04 audit")


def main():
    import m1_u04adaptive as study
    folder = study.DOC/"gaps"
    codes = study.panel()
    require(len(set(codes))==len(codes)==6 and
            sorted(c[-3:] for c in codes)==["P20","P20","P35","P35","P40","P40"],"Invalid panel")
    m,data = study.prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    rows,examples,incidents = [],[],[]
    for code in codes:
        views,trades,stops = inspect(study,m,data,code)
        previous = None
        for bps in gap.BPS:
            row,details,flags = summarize(code,bps,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            if previous:
                require(all(row[k]>=previous[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Decreasing gap severity")
            rows.append(dict(**row,**stops))
            examples.extend(details)
            incidents.extend(flags)
            previous = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],
              stops,flush=True)
    verify_controls(rows)
    folder.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(items[0]) if items else [k for k in examples[0] if k!="measure"]
        with (folder/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes,rows,examples),encoding="utf8")


def report(codes,rows,examples):
    idx = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# U04 | Adverse price gaps","",
           "We tested an abrupt 0.5%, 1% or 2% adverse price move at each exposed minute open. "
           "The table shows the largest loss as a percentage of equity immediately before the move. "
           "A result over 100% indicates possible account exhaustion. The model cannot establish a "
           "negative account balance, a liquidation price or the likelihood of such a move.",
           "",
           "| Strategy | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Warnings at 2% | Nonpositive marks at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    order = sorted(codes,key=lambda c:(c[-3:],not c.startswith("U04-")))
    for c in order:
        small,mid,large = [idx[c,b/100] for b in gap.BPS]
        out.append(f'| {c} | {large["held_minutes"]:,} | {large["peak_exposure"]:.2f}× | '
                   f'{small["max_loss_pct"]:.2f}% | {mid["max_loss_pct"]:.2f}% | '
                   f'{large["max_loss_pct"]:.2f}% | {large["margin_warning"]} | {large["nonpositive"]} |')
    test = idx[order[-1],2.]
    out += ["","The last two columns count minutes with open positions. Warnings include every mark at or "
            "below 20% of held margin, including nonpositive values. Consecutive observations can "
            "represent the same positions.","",
            f'For {order[-1]}, a 2% jump would have crossed every live stop at '
            f'{test["crossed_all"]:,} of {test["held_minutes"]:,} exposed minute opens. '
            'The 6× order limit restricts the quantity at risk. A trailing stop cannot ensure a '
            'fill at the trigger if the price jumps past it.',""]
    for c in order[-2:]:
        x = next(r for r in examples if r["code"]==c and r["jump_pct"]==2.
                 and r["measure"]=="largest_pct")
        out.append(f'- {c} reached its largest percentage loss under a 2% jump at {x["minute"]} '
                   f'broker time. A move from ${x["bid"]:,.2f} to ${x["shock_bid"]:,.2f} on the bid '
                   f'cost ${x["lost_usd"]:,.2f} against ${x["equity"]:,.2f} of equity in this scenario.')
    out += ["","## How to interpret this test","",
            "Each $1,000 account uses the 231 MT5 sessions from February 2 to December 22, 2026. "
            "Exposure is total bid value of all open lots divided by current net liquidation equity. "
            "The observer records live stops after opening fills, exits and stop updates, before the "
            "minute’s high and low. We verified every remaining quantity, final stop, margin and "
            "archived bid quote. We also rebuilt all eligible trailing stops from the preceding "
            "14 completed candles and checked each move against the account log.",
            "",
            "At each observation the bid jumps down for buys or up for sells, rounded outward to "
            "cents. The ask stays $0.22 above the bid. Every position is valued at the executable "
            "side, with $0.10 adverse movement per fill and $0.07 round-trip fee per ounce. A stop "
            "crossed by the jump has no assumed fill at a skipped price. We calculate margin on "
            "entry quotes using 1:500 leverage.",
            "",
            "Every shock starts from a fresh copy of the historical portfolio. The test estimates "
            "exposure to sudden moves only. It omits spread widening, execution delays and the "
            "broker’s liquidation sequence. The largest gap loss is separate from historical drawdown.",
            "",
            "The instrumented and standard replays matched for all six accounts. All nine original "
            "U04 summaries matched the earlier gap tests.",
            "",
            "[All results](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_u04adaptive_gaps.py`.",""]
    return "\n".join(out)


if __name__=="__main__":
    main()
