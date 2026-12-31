"""Verify entry filters and measure adverse jumps at exposed 2026 M1 opens offline."""
from pathlib import Path
import csv
import sys

if __name__ == "__main__":
    def offline(event, args):
        if event == "socket.connect" or (event == "import" and args[0].split(".")[0] == "MetaTrader5"):
            raise RuntimeError("Offline archive only")
    sys.addaudithook(offline)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import m1_levelentry as model
import m1_ueadaptive as prior
from m1_ueadaptive_gaps import EPS, compare, gap, orders, require, summarize

BENCH = ("E03Q", "U04", "UE48")
FILTERS = tuple(f"LE{x:02}" for x in range(1, 7))
PARENTS = {**{n: n for n in BENCH}, **dict.fromkeys(FILTERS[:5], "E03Q"), "LE06": "UE48"}


def levels(m, i, p):
    """Rebuild each signal from the 35 closed M1 candles and a fixed block range."""
    minute = int(m["time"][i])
    hour = minute % 86400 // 3600
    require(9 <= hour < 19 and (minute//86400+3) % 7 < 5, "Proposal outside eligible hours")
    block = 9 if hour < 12 else 12 if hour < 15 else 15
    first = i-(minute//60 % 1440-60*block)
    require(first >= 60 and minute-m["time"][first-60] == (i-first+60)*60, "Session coverage")
    atr, side = p.atr, p.side
    reference, last = m[i-35:i-5], m[i-5:i]
    body = side*(last["close"][-1]-last["open"][-1])
    close = last["close"][-1]

    def pattern(s):
        # Flip sells into a support test. All distances are in quote currency.
        support = reference["low"].min() if s == 1 else -reference["high"].max()
        o, c = s*last["open"]-support, s*last["close"]-support
        wick = (last["low"] if s == 1 else -last["high"])-support
        sweep = any(lo <= -.05*atr+EPS and min(a, b) >= -EPS for a, b, lo in zip(o, c, wick))
        failed = min(c[:-1]) <= -.05*atr+EPS and c[-1] > 0
        reject = any(abs(lo) <= .20*atr+EPS and min(a, b)-lo+EPS >= .25*atr and b >= -EPS
                     for a, b, lo in zip(o, c, wick))
        return (sweep, failed, reject), c[-1]

    here, reclaim = pattern(side)
    other, opposition = pattern(-side)
    start = m[first-60:first]
    lo, hi = start["low"].min(), start["high"].max()

    def aligned(n):
        end = i-minute//60 % n
        return side*(m["close"][end-1]-m["open"][end-n]) > 0

    inside = lo <= close <= hi and side*(close-(hi+lo)/2) > EPS
    beyond = side*(close-(hi if side == 1 else lo)) > EPS
    session = beyond or (inside and body > 0 and (aligned(5) or aligned(15)))
    favorable = body > EPS and reclaim+EPS >= .1*atr
    against = any(other) and opposition+EPS >= .1*atr
    combined = not against and (session or (favorable and any(here)))
    tags = tuple(favorable and signal for signal in here)
    label = {9: "09-12", 12: "12-15", 15: "15-19"}[block]
    expected = (side, min(reference["low"]), max(reference["high"]), *tags, against, label, lo, hi, session)
    decisions = tuple(signal and not against for signal in tags)+(session, combined, combined)
    return expected, decisions


def verify_setup(study, series):
    """Check all proposals, including those rejected before position sizing."""
    m, data = series
    _, plans, info = data["U04"]
    _, original, ctx = prior.prepare(study)[1]["U04"]
    require(plans == original and set(info) == set(ctx), "Changed parent signals")
    blocked = {name: set() for name in PARENTS}
    for i, p in plans.items():
        minute = int(m["time"][i])
        expected, flags = levels(m, i, p)
        labels = info[minute].levels
        require(expected == labels and all(getattr(info[minute], k) == v for k, v in vars(ctx[minute]).items()),
                f"Different signal inputs at {model.stamp(minute)}")
        for name, permitted in zip(PARENTS, (True, True, True, *flags)):
            require(model.accepts(name, labels) == permitted, "Entry filter mismatch")
            if not permitted:
                blocked[name].add(minute)
    return blocked


def inspect(series, code, ledgers, blocked):
    class Observed(gap.Observe, model.Book):
        pass

    r, b = model.run(*series, code, gap.EXT_START, gap.EXT_END, book_type=Observed)
    name = code.split("-")[0]
    require(r["sessions"] == 231 and r["code"] == code and r["model"] == b.test_name == name
            and b.name == b.model == model.parent(name) == PARENTS[name], "Coverage or parent mismatch")
    require(b.filtered == blocked[name] and not any(t["opened"] in b.filtered for t in b.ledger),
            "Missed or additional rejections")
    fills = [dict(t, opened=model.stamp(t["opened"]), closed=model.stamp(t["closed"])) for t in b.ledger]
    for label, observed in (("history", [r]), ("trades", fills), ("stops", b.moves)):
        compare(observed, [x for x in ledgers[label] if x["code"] == code], label+" "+code)
    gap.verify(b.ledger, b.snapshots, b.exit_index)
    m, data = series
    times = np.array(list(b.snapshots))
    ix = m["time"].searchsorted(times)
    require(np.all(np.diff(times) > 0) and np.array_equal(m["time"][ix], times)
            and np.array_equal(m["open"][ix], [at.bid for at in b.snapshots.values()]),
            "Missing minute or bid mismatch")
    audit = orders(b, m, data["U04"][1])
    require(all(r[k] == audit[k] for k in ("peak_gross", "attacks", "above_four", "trail_updates")),
            "Exposure or trailing count changed")
    audit.update(proposals=len(data["U04"][1]), filtered=len(b.filtered),
                 confirmed_fills=r["confirmed"], parent=PARENTS[name])
    return b.snapshots.values(), {t["opened"]: t["route"] for t in b.ledger}, audit


def reconcile(rows):
    previous = {(r["code"], float(r["jump_pct"])): r for r in prior.read("gaps/summary")
                if r["code"].split("-")[0] in BENCH}
    require(len(previous) == len(BENCH)*len(gap.BPS), "Missing control data")
    for (code, jump), ref in previous.items():
        row = next(r for r in rows if (r["code"], r["jump_pct"]) == (code, jump))
        require(all(str(row[k]) == value for k, value in ref.items()), f"Changed {code} control stress")


def main():
    codes = model.panel()
    require(tuple(codes) == tuple(n+"-P35" for n in PARENTS), "Unexpected panel")
    ledgers = {k: [r for r in model.read(k) if r.get("phase", "base") == r["cost"] == "base"]
               for k in ("history", "trades", "stops")}
    study = gap.engine(gap.load_extension()[0], gap.EXT_END)
    series = model.prepare(study)
    blocked = verify_setup(study, series)
    rows, examples, incidents = [], [], []
    for code in codes:
        views, routes, audit = inspect(series, code, ledgers, blocked)
        prev = None
        for q in gap.BPS:
            row, details, flags = summarize(code, q, views, len(routes))
            require(row["margin_warning"] == len(flags) == row["nonpositive"]+row["margin_only"],
                    "Incorrect incident count")
            require(not prev or all(row[k] >= prev[k] for k in
                    ("max_loss_pct", "max_loss_usd", "margin_warning", "nonpositive")),
                    "Non-monotonic stress severity")
            losses = [(gap.shock(at, q)["lost_pct"], any(routes[p.opened] == "attack"
                       for p in at.holdings)) for at in views]
            exposed = sum(loss > 10+EPS for loss, _ in losses)
            aggressive = sum(flag for _, flag in losses)
            rows.append(dict(**row, **audit, over_ten=exposed, attack_minutes=aggressive,
                             over_ten_with_attack=sum(loss > 10+EPS and flag for loss, flag in losses)))
            examples.extend(details)
            incidents.extend(flags)
            prev = row
        print(code, len(routes), len(views), row["max_loss_pct"], row["nonpositive"], exposed, flush=True)
    reconcile(rows)
    require(len(rows) == 27 and len(examples) == 81, "Incomplete stress tests")
    folder = model.DOC/"gaps"
    folder.mkdir(parents=True, exist_ok=True)
    for name, items in (("summary", rows), ("extremes", examples), ("incidents", incidents)):
        fields = list(items[0]) if items else [k for k in examples[0] if k != "measure"]
        with (folder/(name+".csv")).open("w", encoding="utf8", newline="") as stream:
            writer = csv.DictWriter(stream, fields)
            writer.writeheader()
            writer.writerows(items)
    (folder/"GAPS.md").write_text(report(codes, rows), encoding="utf8")


def report(codes, rows):
    idx = {(r["code"], r["jump_pct"]): r for r in rows}
    out = ["# Gold entry filters under sudden adverse price moves", "",
           "Each gap column shows the largest drop from equity just before a hypothetical jump. "
           "The study allows up to a 10% loss in the 2% jump.", "",
           "| Strategy | Fills | Exposed minutes | Peak while held | 0.5% gap | 1% gap | 2% gap | Over 10% | Equity ≤ $0 |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for c in codes:
        a, b, d = (idx[c, q/100] for q in gap.BPS)
        out.append(f'| {c} | {d["trades"]} | {d["held_minutes"]:,} | {d["peak_exposure"]:.2f}× | '
                   f'{a["max_loss_pct"]:.2f}% | {b["max_loss_pct"]:.2f}% | '
                   f'{d["max_loss_pct"]:.2f}% | {d["over_ten"]:,} | {d["nonpositive"]:,} |')
    out += ["", "The last two columns count exposed minute opens in the 2% test. A loss above "
            "100% indicates possible account exhaustion. No account was continued at a stressed "
            "value. Adjacent minutes can involve the same trades, so counts cannot estimate odds.", ""]
    out += ["## Effect of the combined filter", ""]
    common = idx["LE05-P35", 2.]
    out += [f'The filter kept {common["proposals"]-common["filtered"]:,} of {common["proposals"]:,} '
            'proposals before applying the original entry checks. Fewer trades still left both '
            'strategies exposed to a similar loss on the worst jump.', ""]
    for name in ("LE05", "LE06"):
        r, original = idx[name+"-P35", 2.], idx[PARENTS[name]+"-P35", 2.]
        out.append(f'- {name} reduced {PARENTS[name]} fills from {original["trades"]} to {r["trades"]}. '
                   f'The largest loss on a 2% jump went from {original["max_loss_pct"]:.3f}% '
                   f'to {r["max_loss_pct"]:.3f}%.')
    out += ["", "## Method", "",
            "The replay uses 231 archived MT5 sessions from February 2 through December 22, 2026, "
            "starting at $1,000 with 1:500 leverage. Order exposure divides total ask value by the "
            "smaller of equity and balance. While held, exposure uses bid value divided by net "
            "liquidation equity.", "",
            "After opening fills, exits and stop updates, we shocked a fresh copy of each exposed "
            "minute before processing its high and low. Bids fell for buys and rose for sells, rounded "
            "outward to cents. The spread stayed at $0.22. The marks include $0.10 slippage per fill "
            "and $0.07 round-trip fees per ounce. Stops can be crossed. Margin warnings use a "
            "diagnostic threshold of 20% of margin held. Actual liquidation and execution are unknown.", "",
            "We independently reconstructed each filter on closed candles and verified every veto. "
            "We matched the standard-cost ledger, stop updates and three earlier controls, and "
            "rechecked decisions, lot sizes, risk limits and active positions from the archived bars.", "",
            "[Summary](summary.csv) · [Worst observations](extremes.csv) · [Flagged minutes](incidents.csv)", "",
            "With the local candle archives and the study’s history, trades and stops CSVs, run "
            "`mt5_bridge\\.venv\\Scripts\\python.exe -B scripts\\research\\m1_levelentry_gaps.py` "
            "from the project root.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    main()
