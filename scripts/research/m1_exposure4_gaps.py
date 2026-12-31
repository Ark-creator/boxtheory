"""Minute-by-minute adverse-gap diagnostics for B02 and U04. Offline candles only."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import m1_frontier_gap as gap
from m1_lab import require

TOL = 1.e-7


def classify(mark,margin):
    """Diagnostic boundaries in dollars, with tolerance for sub-cent arithmetic."""
    require(margin>0,"Open book without margin")
    if mark<=TOL:
        return "nonpositive"
    if mark<=.20*margin+TOL:
        return "margin_only"
    return "above"


def event(code,bps,at):
    # The existing mark already nets both fills and the round-trip fee.
    x = gap.shock(at,bps)
    mark = x.pop("post_equity")
    x.pop("post_net")
    flag = classify(mark,x["margin"])
    # A negative uncapped mark describes stress magnitude only. No book is
    # continued with this value, and it never becomes an account balance.
    return dict(code=code,jump_pct=bps/100,**x,uncapped_mark=mark,
                margin_threshold=.20*x["margin"],flag=flag)


def summarize(code,bps,views,trades):
    rows = [event(code,bps,at) for at in views]
    breaches = [x for x in rows if x["flag"]!="above"]
    exhausted = [x for x in breaches if x["flag"]=="nonpositive"]
    largest = max(rows,key=lambda x:x["lost_pct"])
    lowest = min(rows,key=lambda x:x["uncapped_mark"])
    peak = max(rows,key=lambda x:x["lost_usd"])
    detail = [gap.rounded(dict(measure=name,**row)) for name,row in
              (("largest_pct",largest),("lowest_mark",lowest),("largest_usd",peak))]
    def days(group):
        return len({r["minute"][:10] for r in group})
    summary = dict(code=code,jump_pct=bps/100,trades=trades,held_minutes=len(rows),
                   held_days=days(rows),peak_exposure=max(r["bid_exposure"] for r in rows),
                   max_loss_pct=largest["lost_pct"],max_loss_usd=peak["lost_usd"],
                   lowest_uncapped_mark=lowest["uncapped_mark"],
                   at_least_20_pct=sum(r["lost_pct"]>=20 for r in rows),
                   crossed_any=sum(r["crossed"]>0 for r in rows),
                   crossed_all=sum(r["crossed"]==r["tickets"] for r in rows),
                   margin_warning=len(breaches),margin_days=days(breaches),
                   margin_only=len(breaches)-len(exhausted),
                   nonpositive=len(exhausted),nonpositive_days=days(exhausted))
    return gap.rounded(summary),detail,[gap.rounded(r) for r in breaches]


def table(codes,rows,details):
    index = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# Gold M1 | Adverse gap stress",
           "",
           "**A stop can be crossed before the next executable price.** The percentages below are the "
           "largest uncapped losses relative to equity immediately before a hypothetical move. "
           "A value above 100% means the modeled price change could exhaust the account. "
           "It does not establish a negative account balance, broker liability or liquidation price.",
           "",
           "P20 retains 2% per trade with 3% combined and daily budgets. A40 increases only the combined "
           "budget to 4%. D40 raises both budgets to 4%. P25 through P40 also raise the per-trade ceiling "
           "to 2.5%, 3%, 3.5% and 4%, respectively. S40 increases trade risk only on the strongest tier.",
           "",
           "| Profile | Peak exposure | 0.5% gap | 1% gap | 2% gap | Margin warnings at 2% | Nonpositive marks at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for code in codes:
        a,b,c = (index[code,bp/100] for bp in gap.BPS)
        out.append(f'| {code} | {c["peak_exposure"]:.2f}× | {a["max_loss_pct"]:.2f}% | '
                   f'{b["max_loss_pct"]:.2f}% | {c["max_loss_pct"]:.2f}% | '
                   f'{c["margin_warning"]} | {c["nonpositive"]} |')
    out += ["","Each count is in minutes with open positions. The margin column includes all nonpositive "
            "marks. Adjacent minutes can describe the same position. Counts across scenarios overlap.",
            ""]
    for c in ("B02-P40","U04-P40"):
        if (c,2.) in index:
            x = index[c,2.]
            sample = next(r for r in details if r["code"]==c and r["jump_pct"]==2 and
                          r["measure"]=="largest_pct")
            out.append(f'- {c} had {x["nonpositive"]} nonpositive marks across {x["nonpositive_days"]} '
                       f'dates under the 2% test. Its largest percentage shock was at {sample["minute"]} '
                       f'broker time, with {sample["lots"]:.2f} lots open and ${sample["equity"]:,.2f} of pre-shock equity.')
    out += ["","## Method and limits","",
            "We replayed each $1,000 account on the 231 MT5 sessions from February 2 to December 22, 2026. "
            "The observation occurs immediately after the minute’s opening fills and exits, before its high and low. "
            "All open trades share one direction. Exposure uses total bid notional divided by net liquidation equity.",
            "",
            "At each observation the bid jumps down for buys or up for sells, rounded outward to cents. "
            "The ask remains $0.22 higher. Every position is marked at its executable side with $0.10 adverse movement "
            "per fill and $0.07 round-trip fee per ounce. Both equity marks include the costs. "
            "A crossed stop receives no assumed fill at a skipped price.",
            "",
            "The warning threshold is 20% of margin held before liquidation, calculated at 1:500 from entry quotes. "
            "This diagnostic allows a positive mark to be below that threshold. Nonpositive marks are separately flagged. "
            "We neither model the broker’s liquidation sequence nor assume further trading after a shock. "
            "Each test uses a fresh copy of the historical position. The results provide no estimate of realized "
            "drawdown or probabilities. Spread widening, execution delays and larger gaps remain possible.",
            "",
            "[All three gap sizes](summary.csv) · [Worst observations](extremes.csv) · [All flagged minutes](incidents.csv)",
            "",
            "Reproduce with `scripts/research/m1_exposure4_gaps.py` and the private archives.",""]
    return "\n".join(out)


def main():
    from m1_exposure4 import CODES, DOC, prepare, run, unpack, f
    folder = DOC/"gaps"
    m,data = prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    rows,extremes,incidents = [],[],[]
    for code in CODES:
        parent,_ = unpack(code)
        # The shared inspector reads the stream by code. Higher-risk profiles
        # keep the original parent's signals, sizing each order in a new book.
        views,trades = gap.inspect(m,{**data,code:data[parent]},run,code)
        prior = None
        for bps in gap.BPS:
            row,samples,warnings = summarize(code,bps,views,trades)
            if prior is not None:
                require(all(prior[k]<=row[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Gap severity must be monotonic")
            prior = row
            rows.append(row)
            extremes.extend(samples)
            incidents.extend(warnings)
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],flush=True)
    require(sum(x["margin_warning"] for x in rows)==len(incidents) and
            all(x["margin_only"]+x["nonpositive"]==x["margin_warning"] for x in rows),
            "Incident count mismatch")
    for file,records in (("summary",rows),("extremes",extremes),("incidents",incidents)):
        f.pace.save(file,records,folder)
    (folder/"GAPS.md").write_text(table(CODES,rows,extremes),encoding="utf8")


if __name__=="__main__":
    main()
