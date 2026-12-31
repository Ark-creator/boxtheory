"""Compare extra closed-candle setups at fixed risk, using archived bars only."""
import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_refine import (DEC, START, END, DAY, ROOT, DATA, TICK_START, TRANSFER_START,
                       TRANSFER_END, TRANSFER_SPREAD, Refine, Features, fixtures,
                       rules, load_inputs, load_transfer, append_day, development, encode)
from m1_setups import Setup
from m1_sizing import simulate
from check_m1_history import date_label

STUDY = ROOT / "docs/research/m1-activity-2026-12-17"
CONTROL = "round19"


def variants(model):
    f = model.feat
    control = model.plans(19)
    reference = {CONTROL: control}
    trending = f.trend
    fast = f.atr >= 2
    afternoon = f.m["time"][f.i] % DAY >= 14 * 3600
    m15, m30 = model.body[15], model.body[30]

    def failure(width, direction, *, morning=False, either=False):
        low, high = f.bounds(f.m, f.i - 2, width)
        edge = np.where(direction == 1, high, low)
        up15, up30 = m15 == direction, m30 == direction
        ok = ((direction != 0) & fast & (morning | afternoon)
              & ((up15 | up30) if either else (up15 & up30))
              & (direction * (f.pc - f.po) > 0) & (direction * (f.pc - edge) > 0)
              & (direction * (f.c - f.o) < 0) & (direction * (f.c - edge) < 0))
        return f.build(np.where(ok, -direction, 0), edge)

    def confirmed(direction):
        wick = np.where(direction == 1, f.ph, f.pl)
        return (direction * (f.c - f.o) > 0) & (direction * (f.c - wick) > 0)

    # The earlier rejection must already have been legal at its own decision.
    prev = [f.old.get(i - 1, Setup()) for i in f.i]
    side = np.array([p.side for p in prev])
    periods = np.array([p.period for p in prev])
    pull = f.build(np.where((side == trending) & confirmed(side), side, 0),
                   np.array([p.level for p in prev]), periods)
    slow = {i: p for i, p in pull.items() if p.period >= 100}
    quick = {i: p for i, p in pull.items() if p.period in (25, 50)}

    # Reference the M5 candle that was fully closed BEFORE either M1 setup
    # candle began. At :00 or :01 the most recent M5 includes part of the setup.
    end = f.i - 2 - (f.m["time"][f.i - 2] // 60 % 5)
    low, high = f.bounds(f.m, end, 5)
    level = np.where(trending == 1, low, high)
    extreme = np.where(trending == 1, f.pl, f.ph)
    reclaim = (fast & (trending * (extreme - level) < 0) & (trending * (f.pc - level) > 0)
               & (trending * (f.pc - f.po) > 0) & confirmed(trending))
    reject = f.build(np.where(reclaim, trending, 0), level)
    all_day = failure(30, trending, morning=True)
    shorter = failure(15, trending)
    additions = {
        "morning": all_day,
        "range15": shorter,
        "either": failure(30, trending, either=True),
        "slow": slow,
        "fast": quick,
        "sweep20": f.signals(2),
        "retest": f.signals(3),
        "reject5": reject,
        "local15": failure(15, m15.astype(int), morning=True),
        "combined": reject | slow | shorter | all_day,
    }
    # Give the original plan priority. Replaying the combined stream still
    # matters because positions, losses and cooldowns can displace later trades.
    return reference | {key: extra | control for key, extra in additions.items()}


def measure(model, signals, start, end, cost=1, *, daily=None, **kwargs):
    rows = []
    run = simulate(model.feat.m, signals, rules(19), start, end, cost=cost, ledger=rows, **kwargs)
    counts = Counter(t["opened"] // DAY for t in rows)
    if daily is not None:
        times = model.feat.m["time"]
        for date in np.unique(times[(times >= start) & (times < end)] // DAY):
            trades = [t for t in rows if t["opened"] // DAY == date]
            exits = Counter(t["reason"] for t in trades)
            daily[date_label(date * DAY)] = [len(trades), exits["target"],
                                              exits["stop"] + exits["tie_stop"], exits["time"],
                                              format(sum(t["usd"] for t in trades), ".6f")]
    histogram = Counter(counts.values())
    histogram[0] = run["days"] - len(counts)
    stop, target, duration = [], [], []
    for t in rows:
        quote = t["entry"] - t["side"] * .10 * cost
        distance = t["side"] * (quote - t["sl"])
        room = t["side"] * (t["tp"] - quote)
        if not (t["sl"] > 0 and t["tp"] > 0 and distance > 0 and
                distance - 1e-8 <= room <= 2 * distance + 1e-8):
            raise ValueError("Missing or invalid protective prices")
        stop.append(distance)
        target.append(room)
        duration.append((t["closed"] - t["opened"]) / 60)
    volume = sum(t["lots"] for t in rows)
    median = lambda values: round(float(np.median(values)), 4) if values else None
    # Period alone cannot classify the extra trade types in this study.
    run.pop("branches")
    return dict(run, trades_per_day=round(len(rows) / run["days"], 6),
                day_histogram={str(k): histogram[k] for k in sorted(histogram)},
                sl_median=median(stop), tp_median=median(target), minutes_median=median(duration),
                full_targets=sum(int(abs(b - 2*a) < 1e-8) for a, b in zip(stop, target)),
                fees_and_slippage_usd=round(volume * cost * .27, 6),
                spread_usd=None if run["spread"] == "observed" else round(volume * run["spread"], 6))


def compare(model):
    table = {}
    for name, signals in variants(model).items():
        base, stress = (measure(model, signals, START, DEC, c) for c in (1, 2))
        worst = min(base["net_usd"], stress["net_usd"])
        dd = max(base["equity_drawdown_pct"], stress["equity_drawdown_pct"])
        eligible = name != CONTROL and base["closed"] >= 2 * base["days"] and worst > 0 and dd <= 2
        table[name] = dict(base=base, stress=stress, worst_net_usd=worst, worst_dd=dd, eligible=eligible)
        print(name, base["closed"], base["trades_per_day"], base["net_usd"], stress["net_usd"], dd, eligible)
    fastest = max((k for k in table if k != CONTROL), key=lambda k: table[k]["base"]["closed"])
    picked = max((k for k in table if table[k]["eligible"]), default=None,
                 key=lambda k: (table[k]["worst_net_usd"], -table[k]["worst_dd"]))
    return dict(plan_sha256=hashlib.sha256((STUDY / "PLAN.md").read_bytes()).hexdigest(),
                selected=picked, busiest=fastest, development=table)


def check(selection, bars, ticks, audit, export=False):
    merged, extra = append_day(bars)
    other, earlier = load_transfer()
    broker, transfer = Refine(Features(merged)), Refine(Features(other))
    data = {engine: variants(engine) for engine in (broker, transfer)}
    if export:
        folder = DATA.parent / STUDY.name
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("reject5", "local15"):
            for engine, tag in ((broker, "broker"), (transfer, "transfer")):
                fixtures(engine.feat, data[engine][name], folder / f"{name}-{tag}.json")
    pick = selection["selected"]
    results, days = {}, {}
    for name in dict.fromkeys([CONTROL, pick, selection["busiest"]]):
        if not name:
            continue
        results[name] = {}
        for period, model, start, end, tape, spread in (
            ("development", broker, START, DEC, None, .22),
            ("december", broker, DEC, END + DAY, None, .22),
            ("ticks", broker, TICK_START, END, ticks, .22),
            ("transfer", transfer, TRANSFER_START, TRANSFER_END, None, TRANSFER_SPREAD),
            ("broker", broker, START, END + DAY, None, .22),
        ):
            tests = [("base", 1, 0), ("stress", 2, 0)]
            if tape is not None:
                tests.append(("delay", 1, 1))
            cases = results[name][period] = {}
            for key, cost, delay in tests:
                daily = days.setdefault(name, {}) if (period, key) == ("broker", "base") else None
                r = measure(model, data[model][name], start, end, cost, daily=daily,
                            ticks=tape, delay=delay, spread=spread)
                if period == "development" and r != selection["development"][name][key]:
                    raise ValueError("Later data changed development results")
                cases[key] = r
                print(name, period, key, r["closed"], r["trades_per_day"], r["net_usd"], r["equity_drawdown_pct"])
    passed = bool(pick and all(
        results[pick]["development"][key]["net_usd"] > results[CONTROL]["development"][key]["net_usd"]
        and all(results[pick][period][key]["closed"] >= 10 and results[pick][period][key]["net_usd"] > 0
                for period in ("december", "ticks", "transfer")) for key in ("base", "stress")))
    with (STUDY / "daily.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        fields = ("trades", "tp", "sl", "timeout", "net_usd")
        writer.writerow(["broker_date"] + [f"{name}_{field}" for name in days for field in fields])
        for date in sorted(days[CONTROL]):
            writer.writerow([date] + [item for summary in days.values() for item in summary[date]])
    return dict(selection_sha256=hashlib.sha256(encode(selection)).hexdigest(), passed=passed,
                broker=audit, extra_day=extra, transfer=earlier, cases=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--freeze", action="store_true")
    actions.add_argument("--check", action="store_true")
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures and not args.check:
        parser.error("--fixtures requires --check")
    bars, ticks, audit = load_inputs()
    selection = compare(development(bars))
    print("Selected", selection["selected"], "busiest", selection["busiest"])
    path = STUDY / "selection.json"
    if args.freeze and not path.exists():
        with path.open("xb") as stream:
            stream.write(encode(selection))
    if args.check or args.freeze:
        if not path.exists() or path.read_bytes() != encode(selection):
            raise ValueError("Missing or different frozen selection")
    if args.check:
        validation = check(selection, bars, ticks, audit, args.fixtures)
        (STUDY / "validation.json").write_bytes(encode(validation))
        print("Passed", validation["passed"])
