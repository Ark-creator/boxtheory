"""Offline T01A jump sensitivity with paired replays and P20 reference checks."""
import csv
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_exposure4_gaps import gap,summarize
from m1_frontier_protect import DEST
from m1_lab import read,require
from m1_t01a import CODES,DOC,prepare,run


def verify_control(rows):
    old = {float(r["jump_pct"]):r for r in read("gaps",DEST) if r["code"]=="T01A"}
    keys = ("trades","held_minutes","max_loss_pct","max_loss_usd","crossed_any","crossed_all",
            "margin_warning","nonpositive")
    for current in rows:
        if current["code"].endswith("P20"):
            ref = old.pop(current["jump_pct"])
            require(all(current[k]==float(ref[k]) for k in keys)
                    and current["peak_exposure"]==float(ref["max_bid_exposure"])
                    and current["lowest_uncapped_mark"]==float(ref["min_equity"]),
                    "T01A control changed")
    require(not old,"Missing T01A P20 controls")


def report(rows,examples):
    index = {(r["code"],r["jump_pct"]):r for r in rows}
    out = ["# T01A | Sudden price gaps","",
           "Each percentage is the largest immediate loss relative to equity just before a hypothetical "
           "adverse jump. We tested every minute open with positions on the base MT5 candle replay "
           "from February 2 to December 22, 2026. Each account started at $1,000.",
           "",
           "| Profile | Held minutes | Peak exposure | 0.5% gap | 1% gap | 2% gap | Margin warnings at 2% | Nonpositive marks at 2% |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for c in CODES:
        small,mid,large = [index[c,b/100] for b in gap.BPS]
        out.append(f'| {c} | {large["held_minutes"]:,} | {large["peak_exposure"]:.3f}× | '
                   f'{small["max_loss_pct"]:.3f}% | {mid["max_loss_pct"]:.3f}% | '
                   f'{large["max_loss_pct"]:.3f}% | {large["margin_warning"]} | {large["nonpositive"]} |')
    x = next(r for r in examples if r["code"].endswith("P40") and r["jump_pct"]==2.
             and r["measure"]=="largest_pct")
    out += ["",f'At {x["minute"]} broker time, the largest P40 percentage loss under a 2% jump '
            f'was ${x["lost_usd"]:,.2f} on ${x["equity"]:,.2f} of equity. The bid moved from '
            f'${x["bid"]:,.2f} to ${x["shock_bid"]:,.2f} in this scenario. '
            f'The jump crossed {x["crossed"]} of {x["tickets"]} open stops.',
            "",
            "The 6× limit applies to the combined order value at submission. The exposure column uses "
            "the bid value of all open positions divided by current net liquidation equity. Price moves "
            "and costs can lift this ratio above six. A larger planned risk budget can still run into "
            "the same quantity limit. A stop cannot guarantee execution at a skipped price.",
            "",
            "## Method and checks","",
            "Each observation follows the minute’s opening exits and fills and precedes its high and low. "
            "The bid jumps down for longs or up for shorts, rounded outward to cents. We hold the spread "
            "at $0.22 and value all open positions at the executable side, with $0.10 adverse movement per "
            "fill and $0.07 round-trip fee per ounce. Both equity marks include these costs.",
            "",
            "We flag a warning if the stressed mark reaches or falls below 20% of held margin, using "
            "1:500 leverage on entry quotes. Counts are in minutes and include any nonpositive marks. "
            "Each minute is a separate scenario and consecutive minutes may describe the same tickets. "
            "These results measure sensitivity only. They do not estimate probabilities, realized drawdown "
            "or broker liquidation outcomes. Wider spreads, larger jumps and delays remain possible.",
            "",
            "Every observed fill matched a second replay. We checked archived minute opens, open quantities, "
            "margin and costs. All three P20 shocks matched the earlier T01A control.",
            "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)",
            "",
            "Reproduce with the private archives and `scripts/research/m1_t01a_gaps.py`.",""]
    return "\n".join(out)


def main():
    out = DOC/"gaps"
    m,data = prepare(gap.engine(gap.load_extension()[0],gap.EXT_END))
    rows,examples,incidents = [],[],[]
    require(len(CODES)==5 and {c[-3:] for c in CODES}=={"P20","P25","P30","P35","P40"},
            "Unexpected profiles")
    for code in CODES:
        views,trades = gap.inspect(m,{**data,code:data["T01"]},run,code)
        previous = None
        for bps in gap.BPS:
            row,details,flags = summarize(code,bps,views,trades)
            require(row["margin_warning"]==len(flags)==row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            if previous:
                require(all(row[k]>=previous[k] for k in
                            ("max_loss_pct","max_loss_usd","margin_warning","nonpositive")),
                        "Decreasing gap severity")
            rows.append(row)
            examples.extend(details)
            incidents.extend(flags)
            previous = row
        print(code,trades,len(views),row["max_loss_pct"],row["margin_warning"],row["nonpositive"],flush=True)
    verify_control(rows)
    out.mkdir(parents=True,exist_ok=True)
    for name,items in (("summary",rows),("extremes",examples),("incidents",incidents)):
        fields = list(items[0]) if items else [k for k in examples[0] if k!="measure"]
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
            writer = csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader()
            writer.writerows(items)
    (out/"GAPS.md").write_text(report(rows,examples),encoding="utf8")


if __name__=="__main__":
    main()
