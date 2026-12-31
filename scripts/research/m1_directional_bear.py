"""Post-hoc E03Q vs Bear accounting using existing ledgers, with no strategy reruns."""
import csv
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2]/"docs/research/m1-directional-mt5-2026-12-29"
OUT = SOURCE/"bear"
CODES = ("E03Q-P35","Bear-P35")
ZERO = D("0.0000")
MEASURES = ("rejected_effect","other_missing_effect","added_net","size_delta","exit_delta","net_delta")


def require(ok,why):
    if not ok:
        raise ValueError(why)


def rows(name):
    with (SOURCE/name).open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            if r["code"] in CODES and r.get("phase","base")=="base":
                yield r


def save(name,records):
    with (OUT/name).open("x",encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


def rejected_by(t):
    if not t or t["side"]=="1":
        return ""
    flags = []
    if D(t["body"])>=0:
        flags.append("M1")
    if t["m5"]!="-1":
        flags.append("M5")
    if "-1" not in (t["m15"],t["m30"]):
        flags.append("M15/M30")
    return " ".join(flags)


def net(t):
    return D(t["usd"]).quantize(ZERO) if t else ZERO


def compare_pair(tag,baseline,test):
    """Match the minute and direction and explicitly verify price, fill and bracket."""
    result = []
    for key in sorted(set(baseline)|set(test)):
        a,b = baseline.get(key),test.get(key)
        name = (a or b)["opened"]
        require(not rejected_by(b),"Bear retained a rejected sell")
        sized,exited = ZERO,ZERO
        if a and b:
            require(all(a[k]==b[k] for k in ("entry","entry_ms","period","original_sl","tp")),
                    "Different order within matched minute")
            status = "shared"
            la,lb = D(a["lots"]),D(b["lots"])
            # Symmetric product difference. Conserves dollar P&L even if both change.
            pa,pb = net(a)/la,net(b)/lb
            sized = ((lb-la)*(pa+pb)/2).quantize(D(".00000001"))
            exited = ((lb+la)*(pb-pa)/2).quantize(D(".00000001"))
        elif b:
            status = "added"
        elif rejected_by(a):
            status = "rejected"
        else:
            status = "other_missing"
        row = dict(**tag,date=name[:10],opened=name,side=(a or b)["side"],status=status,
                   failed_confirmation=rejected_by(a),e03q_lots=a and a["lots"],bear_lots=b and b["lots"],
                   e03q_close=a and a["closed"],bear_close=b and b["closed"],
                   e03q_net=net(a),bear_net=net(b),
                   rejected_effect=-net(a) if status=="rejected" else ZERO,
                   other_missing_effect=-net(a) if status=="other_missing" else ZERO,
                   added_net=net(b) if status=="added" else ZERO,size_delta=sized,exit_delta=exited,
                   net_delta=net(b)-net(a))
        require(sum(row[k] for k in MEASURES[:-1])==row["net_delta"],"P&L does not reconcile")
        result.append(row)
    return result


def aggregate(group):
    return {key:sum((t[key] for t in group),ZERO) for key in ("e03q_net","bear_net",*MEASURES)}


def main():
    results,by_day,summary,concentration = [],[],[],[]
    for source,ledger,account in (("history","trades.csv","history.csv"),
                                  ("quotes","quotes/trades.csv","quotes/fixed.csv")):
        def label(t):
            return ("base" if t["scenario"]=="main" else "stress") if source=="quotes" else t["cost"]
        checks = {(label(t),t["code"]):t for t in rows(account)}
        books = defaultdict(dict)
        for t in rows(ledger):
            side = int(t["side"])
            require(side in (1,-1) and t["partial_lots"] in ("0.0","0"),"Unexpected fill")
            fee = D(".07") if label(t)=="base" else D(".14")
            pnl = D(t["lots"])*(side*(D(t["exit"])-D(t["entry"]))-fee)
            require(pnl.quantize(ZERO)==net(t),"Order net does not match")
            book,key = books[label(t),t["code"]],(t["opened"],side)
            require(key not in book,"Ambiguous entry key")
            book[key] = t
        for cost in ("base","stress"):
            for code in CODES:
                account_row = checks[cost,code]
                trades = books[cost,code]
                require(int(account_row["sessions"])==(231 if source=="history" else 15)
                        and int(account_row["trades"])==len(trades)
                        and D(account_row["net"])==sum(map(net,trades.values())),"Account mismatch")
            tag = dict(source=source,cost=cost)
            details = compare_pair(tag,*(books[cost,code] for code in CODES))
            results.extend(details)
            dates = defaultdict(list)
            for t in details:
                dates[t["date"]].append(t)
            daily = [dict(**tag,date=day,rejected=sum(x["status"]=="rejected" for x in g),
                          added=sum(x["status"]=="added" for x in g),**aggregate(g))
                     for day,g in sorted(dates.items())]
            by_day.extend(daily)
            blocked = [t for t in details if t["status"]=="rejected"]
            total = aggregate(details)
            require(total==aggregate(daily),"Daily aggregation")
            summary.append(dict(**tag,**total,shared=sum(t["status"]=="shared" for t in details),
                rejected=len(blocked),rejected_wins=sum(t["e03q_net"]>0 for t in blocked),
                rejected_losses=sum(t["e03q_net"]<0 for t in blocked),
                avoided_loss=sum(max(ZERO,t["rejected_effect"]) for t in blocked),
                missed_gain=sum(max(ZERO,-t["rejected_effect"]) for t in blocked),
                other_missing=sum(t["status"]=="other_missing" for t in details),
                added=sum(t["status"]=="added" for t in details),
                shared_lot_changes=sum(t["status"]=="shared" and t["e03q_lots"]!=t["bear_lots"] for t in details),
                rejected_dates=sum(t["rejected"]>0 for t in daily),
                beneficial_rejected_dates=sum(t["rejected_effect"]>0 for t in daily),
                rejected_to_june=sum((t["rejected_effect"] for t in daily if t["date"]<"2026-07-01"),ZERO),
                rejected_since_july=sum((t["rejected_effect"] for t in daily if t["date"]>="2026-07-01"),ZERO)))
            for key in ("rejected_effect","net_delta"):
                winners = sorted((t for t in daily if t[key]>0),key=lambda t:-t[key])
                for n in (1,3,5):
                    best = winners[:n]
                    subtotal = sum((t[key] for t in best),ZERO)
                    concentration.append(dict(**tag,metric=key,top_n=n,available=len(best),
                                      dates=" ".join(t["date"] for t in best),total=total[key],
                                      removed=subtotal,remaining=total[key]-subtotal))
    OUT.mkdir(exist_ok=True)
    files = {"summary.csv":summary,"effects.csv":results,"days.csv":by_day,"concentration.csv":concentration}
    require(not any((OUT/name).exists() for name in files),"Existing results retained")
    for name,records in files.items():
        save(name,records)
    print("Reconciled four paired ledgers,",len(results),"unique order comparisons")


if __name__=="__main__":
    main()
