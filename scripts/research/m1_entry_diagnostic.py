"""Attribute the archived L21 baseline on four fixed MT5 windows. Offline only."""
import csv
import sys
from functools import partial
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_adds as adds
import m1_execution_2025 as earlier
from check_m1_history import require
from m1_quality import JAN, january

DEST = adds.ROOT / "docs/research/m1-entry-mt5-2026-12-26/diagnostic"
L21 = next(c for c in adds.POLICIES if c.name == "L21")
GROUPS = {
    "all": ("trades",),
    "signal": ("regular", "breakout"),
    "position": ("fresh", "add"),
    "side": ("buy", "sell"),
    "band": ("earlier", "later"),
    "relative_atr": ("lower", "equal_or_higher"),
    "entry_cost_to_atr": ("below_20pct", "20_to_40pct", "40pct_or_more"),
    "signal_range": ("below_1.5atr", "1.5atr_or_more"),
}
for dim in ("position", "side", "band", "relative_atr", "entry_cost_to_atr"):
    GROUPS["signal_by_" + dim] = tuple(a + "_" + b for a in GROUPS["signal"] for b in GROUPS[dim])


def inputs():
    study, _, _, _ = earlier.history(np.load(earlier.CACHE, allow_pickle=False))
    yield "older", study, earlier.START, earlier.END, 80, None
    bars, tape, coverage, _ = adds.history()
    require(len(coverage) == 15 and len(tape) == 6416280, "Quote history changed")
    yield "jan", january(bars), JAN, adds.EXT_START, 17, None
    yield "base", adds.engine(bars, adds.EXT_END), adds.EXT_START, adds.EXT_END, 231, None
    yield "quotes", adds.engine(bars, adds.FINAL), adds.TICK_START, adds.FINAL, 15, tape


def labels(trade, plan, m, i, spread, slip, fee):
    """Use only candles ending before the entry and its first quoted spread."""
    t, side = trade["opened"], trade["side"]
    require(i >= 75 and m["time"][i] == t and t - m["time"][i-75] == 75*60,
            "Missing prior M1 history")
    require(side == plan.side and trade["period"] == plan.period and 9 <= t//3600 % 24 < 19,
            "Unexpected L21 signal")
    prev, recent = m["close"][i-75:i-1], m[i-74:i]
    tr = np.maximum(recent["high"], prev) - np.minimum(recent["low"], prev)
    atr = round(float(tr[-14:].mean()), 8)
    require(atr > 0 and abs(atr - plan.atr) < 1e-7, "Signal ATR mismatch")
    estimate = (spread + 2*slip + fee) / atr
    width = m["high"][i-1] - m["low"][i-1]
    source = "breakout" if plan.period == 1 else "regular"
    group = dict(all="trades", signal=source, position="add" if trade["added"] else "fresh",
                 side="buy" if side == 1 else "sell",
                 band="earlier" if t//3600 % 24 < 14 else "later",
                 relative_atr="lower" if atr < round(float(tr[:60].mean()), 8) else "equal_or_higher",
                 entry_cost_to_atr="below_20pct" if estimate < .20-1e-9 else
                                   "20_to_40pct" if estimate < .40-1e-9 else "40pct_or_more",
                 signal_range="1.5atr_or_more" if width + 1e-9 >= 1.5*atr else "below_1.5atr")
    for dim in GROUPS:
        if dim.startswith("signal_by_"):
            group[dim] = source + "_" + group[dim.removeprefix("signal_by_")]
    return group


def assign(phase, study, start, end, days, tape):
    signals, hot = adds.inputs(study)
    clock = adds.QuoteClock(tape) if tape is not None else None
    opts = dict(offset=0, ticks=tape) if clock else {}
    factory = partial(adds.AddBook, hot=hot, clock=clock)
    result, book = adds.replay(L21, study, signals, factory, phase, start, end, **opts)
    rows = adds.read("ticks" if clock else "candles", adds.DOC)
    archived_phase = "all" if clock else phase
    ref, = [r for r in rows if r["test"] == "L21" and r["phase"] == archived_phase
            and r.get("timing", "instant") == "instant"]
    adds.assert_control(result, ref)
    require(days == result["days"] == int(ref["days"]) and
            all(result[k] == int(ref[k]) for k in ("adds", "wins")), "Archive mismatch")
    if phase in ("base", "quotes"):
        prior = [r for r in adds.read("tick-trades" if clock else "trades", adds.DOC)
                 if r["test"] == "L21" and r.get("timing", "instant") == "instant"]
        for trade, archived in zip(adds.ledger_entries(L21, book), prior, strict=True):
            require(all(str(trade[k]) == archived[k] for k in ("opened", "closed", "side", "added", "period"))
                    and all(abs(trade[k]-float(archived[k])) < 1e-7 for k in ("usd", "friction")),
                    "Different archived trade")
    m = study.f.m
    tagged = []
    for trade in book.ledger:
        t = trade["opened"]
        i = int(m["time"].searchsorted(t))
        if clock:
            tick = tape[clock.ms.searchsorted(t * 1000)]
            require(int(tick["time_msc"]) == t * 1000 + trade["entry_ms"], "Expected first quote")
            bid, ask = tick["bid"], tick["ask"]
        else:
            bid = m["open"][i]
            ask = bid + result["spread"]
        fill = ask + book.slip if trade["side"] == 1 else bid - book.slip
        require(abs(fill - trade["entry"]) < 1e-7, "Incorrect entry quote")
        group = labels(trade, signals["L21"][i], m, i, ask - bid, book.slip, book.fee)
        tagged.append((group, trade["usd"], trade["friction"]))
    return tagged, ref


def breakdown(tagged, ref):
    out = {}
    for dim, buckets in GROUPS.items():
        totals = np.zeros(4)
        for bucket in buckets:
            matched = [(net, cost) for labels_, net, cost in tagged if labels_[dim] == bucket]
            stats = (len(matched), sum(net > 0 for net, _ in matched),
                     sum(net for net, _ in matched), sum(cost for _, cost in matched))
            totals += stats
            out[dim, bucket] = dict(trades=stats[0], wins=stats[1],
                                    net_usd=round(float(stats[2]), 6), cost_usd=round(float(stats[3]), 6))
        expected = [float(ref[k]) for k in ("closed", "wins", "net_usd", "costs_usd")]
        np.testing.assert_allclose(totals, expected, atol=1e-6, rtol=0, err_msg=dim)
    return out


def main():
    output = {}
    for args in inputs():
        phase = args[0]
        table = breakdown(*assign(*args))
        for (dim, bucket), values in table.items():
            row = output.setdefault((dim, bucket), dict(group=dim, bucket=bucket))
            row.update({phase + "_" + k: value for k, value in values.items()})
        print(phase, table["all", "trades"])
    DEST.mkdir(parents=True, exist_ok=True)
    with (DEST / "contributions.csv").open("w", encoding="utf-8", newline="") as stream:
        rows = list(output.values())
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (DEST / "README.md").write_text(NOTES, encoding="utf-8")


NOTES = """# L21 entry contributions before tuning

Breakouts before 14:00 lost money in all four samples. The 2025 loss was $19.98 over 37 trades, January lost $30.58 over 15, the 2026 base run lost $64.82 over 128, and the quote replay lost $11.87 over six. Later breakouts earned $190.63 in the base run but lost $29.89 in 2025 and $6.21 in the quote replay.

Regular signals from 14:00 onward were positive in all four samples, though the quote result came from one trade. The direction of the overall gains also changed. Sells contributed $388.19 during the base run but lost $66.40 in 2025 and $26.63 on the quote sample.

The [table](contributions.csv) partitions trades already taken by L21. Each group separately reconciles to the original [candle](../../m1-adds-mt5-2026-12-26/candles.csv) or [instant quote](../../m1-adds-mt5-2026-12-26/ticks.csv) totals for trades, wins, net profit and friction. Do not sum different groups. These figures cannot show what would have happened if a signal had been disabled. Changing a trade can change later eligibility, sizing and costs.

Each replay starts at $1,000. Older covers 80 accepted sessions from August 25 through December 31, 2025. Jan covers 17 sessions from January 8 through January 30, 2026. Base covers 231 from February 2 through December 22, 2026. Quotes uses the first bid and ask on 15 sessions from December 4 through December 24, 2026. It overlaps the base dates and is a separate execution check. All prices come from the pinned XAUUSD-STDc MT5 archive.

* A breakout is the confirmed momentum signal. Regular means the original signal, which takes priority when both trigger. An add joins an existing position. A fresh trade starts from flat.
* Earlier covers broker times 09:00–13:59. Later covers 14:00–18:59. The range row compares the last closed M1 candle's high minus low with 1.5 times ATR14.
* Relative ATR compares the mean of the last 14 completed M1 true ranges with the mean of the 60 immediately before those 14.
* Entry cost divided by ATR uses the entry spread plus $0.10 estimated slippage per fill and $0.07 in fees per ounce for a round trip. The candle spread is $0.22. The middle band includes 20% and excludes 40%. These fixed labels describe the entries.
* Cost in dollars is the realized model attribution across lots. The bid-based model attributes spread at entry on buys and exit on sells, so quote costs may differ from the entry estimate. Net profit already includes those costs.

Sparse groups and changing price conditions limit comparisons. Candle fills assume an intraminute price path. No new rules or simulated orders were added.
"""


if __name__ == "__main__":
    main()
