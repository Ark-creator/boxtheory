"""Sequential M1 gold trials. Development scores never include December or transfer returns."""
import argparse
import hashlib
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, ROOT, START, END, label
from check_m1_history import TICK_START, load_inputs, date_label
from m1_setups import Setup, candidate_indices, setups, window
from m1_transfer import load_transfer, TRANSFER_START, TRANSFER_END, TRANSFER_SPREAD
from replay_m1_swing import Rules, run

REPORT = ROOT / "docs/research/m1-confirmation-2026-12-16"
DEC = label("2026-12-01")
PRIVATE = DATA.parent / REPORT.name


class Features:
    """Arrays indexed by eligible decision, with i denoting the next M1 open."""
    def __init__(self, bars):
        self.bars = bars
        m, h, f, day = [bars[t] for t in ("M1", "H1", "H4", "D1")]
        i, j, k, d = candidate_indices(bars)
        self.i, self.j, self.k, self.d = i, j, k, d
        self.m, self.h, self.f = m, h, f
        self.o, self.hi, self.lo, self.c = (m[key][i - 1] for key in ("open", "high", "low", "close"))
        self.po, self.ph, self.pl, self.pc = (m[key][i - 2] for key in ("open", "high", "low", "close"))
        tr = np.maximum(m["high"][1:], m["close"][:-1]) - np.minimum(m["low"][1:], m["close"][:-1])
        self.atr = np.round(window(tr, 14).mean(axis=1)[i - 15], 8)
        fast, slow, four = self.avg(h, j, 25), self.avg(h, j, 50), self.avg(f, k, 25)
        self.hour = np.where((h["close"][j-1] > fast) & (fast > slow), 1,
                             np.where((h["close"][j-1] < fast) & (fast < slow), -1, 0))
        self.four = np.sign(f["close"][k-1] - four).astype(int)
        self.trend = np.where(self.hour == self.four, self.hour, 0)
        self.swing = self.bounds(m, i, 5)
        self.zones = [self.bounds(m, i - 1, 60), self.bounds(h, j, 6), self.bounds(day, d, 1)]
        self.old = setups(bars)

    @staticmethod
    def avg(bars, end, n):
        return np.round(window(bars["close"], n).mean(axis=1)[end - n], 8)

    @staticmethod
    def bounds(bars, end, n):
        return (window(bars["low"], n).min(axis=1)[end - n],
                window(bars["high"], n).max(axis=1)[end - n])

    def build(self, side, level, period=0):
        # Same structural stops and opposing price levels as the original model.
        s, c, atr = side, self.c, self.atr
        obstacle = np.zeros(len(c))
        for low, high in self.zones:
            boundary = np.where(s == 1, high, low)
            use = (s * (boundary - c) > 0) & ((obstacle == 0) | (s * (obstacle - boundary) > 0))
            obstacle[use] = boundary[use]
        low, high = self.swing
        stop = np.where(s == 1, np.minimum(c - 1.2 * atr, low - .25 * atr),
                        np.maximum(c + 1.2 * atr, high + .25 * atr))
        periods = np.broadcast_to(period, c.shape)
        legal = (s != 0) & (atr > 0) & (self.hi > self.lo) & (self.hi - self.lo <= 2.5 * atr)
        return {int(self.i[x]): Setup(int(s[x]), float(atr[x]), float(stop[x]), float(obstacle[x]),
                                     float(level[x]), int(periods[x])) for x in np.flatnonzero(legal)}

    def signals(self, trial):
        if trial == 0:
            return self.old
        s = self.trend
        follow = (s * (self.c - self.o) > 0) & (s * (self.c - np.where(s == 1, self.ph, self.pl)) > 0)
        if trial == 1:
            # On opening i-1 the rejection from i-2 was known. The close of
            # i-1 must confirm it before a quote from minute i is eligible.
            prev = [self.old.get(x-1, Setup()) for x in self.i]
            ok = np.array([p.side if p.period >= 100 or p.confluence else 0 for p in prev])
            return self.build(np.where((s == ok) & follow, s, 0), np.array([p.level for p in prev]),
                              np.array([p.period for p in prev]))
        if trial == 2:
            low, high = self.bounds(self.m, self.i - 2, 20)
            pivot = np.where(s == 1, low, high)
            swept = (s * (np.where(s == 1, self.pl, self.ph) - pivot) < 0) & (s * (self.pc - pivot) > 0)
            return self.build(np.where(swept & follow, s, 0), pivot)
        low, high = self.bounds(self.m, self.i - 2, 30)
        edge = np.where(s == 1, high, low)
        broke = (s * (self.pc - edge) > 0) & (s * (self.pc - self.po) > 0)
        if trial == 3:
            held = (s * (self.c - self.o) > 0) & (s * (self.c - edge) > 0)
            retest = s * (np.where(s == 1, self.lo, self.hi) - edge)
            return self.build(np.where(broke & held & (abs(retest) <= .35 * self.atr), s, 0), edge)
        back = (s * (self.c - self.o) < 0) & (s * (self.c - edge) < 0)
        if trial == 4:
            return self.build(np.where(broke & back, -s, 0), edge)
        if trial == 5:
            # Simple RSI around 50, scaled to [-1, 1], on the breakout bar.
            changes = window(np.diff(self.m["close"]), 14)[self.i - 16]
            strength = changes.sum(axis=1) / np.maximum(abs(changes).sum(axis=1), 1e-9)
            fade = broke & back & (s * strength >= .40)
            return self.build(np.where(fade, -s, 0), edge)
        high_fade = self.build(np.where(broke & back & (self.atr >= 2), -s, 0), edge)
        if trial == 6:
            return high_fade
        confirmed = self.signals(1)
        quiet = {i: p for i, p in confirmed.items() if p.atr < 2}
        if trial == 7:
            return high_fade | quiet
        if trial == 8:
            return {i: p for i, p in (high_fade | quiet).items() if self.m["time"][i] % 86400 >= 14 * 3600}
        afternoon = {i: p for i, p in high_fade.items() if self.m["time"][i] % 86400 >= 14 * 3600}
        if trial == 9:
            return quiet | afternoon
        if trial == 10:
            return {i: p for i, p in quiet.items() if p.period >= 100} | afternoon
        raise ValueError(trial)


# Index 0 is the unchanged control. Later trials filter explicitly before replay.
TRIALS = [
    ("M1 Swing control", 2., 15),
    ("Slow level rejection and next close beyond the rejection candle", 2., 15),
    ("20-minute sweep, reclaim and second close through the wick", 2, 15),
    ("30-minute trend breakout with a next-candle retest and hold", 2, 15),
    ("Fade failed trend breakout on a close back inside the range", 1.5, 15),
    ("Require simple RSI14 at 70 or 30 before the failed-break reversal", 1.5, 15),
    ("Use failed-break fade only with ATR14 at least 2 USD per ounce", 1.5, 15),
    ("High-volatility fade plus quiet-market two-candle pullbacks", 1.5, 15),
    ("Restrict both regimes to the second half of the session", 1.5, 15),
    ("Restore morning pullbacks and retain only afternoon high-volatility fades", 1.5, 15),
    ("Require SMA100 or SMA200 for quiet pullbacks and keep the afternoon fade", 1.5, 15),
]


def measure(feat, plans, trial, start, end, *, cost=1, slots=2, ticks=None, delay=0, spread=.22):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    _, reward, minutes = TRIALS[trial]
    ledger = PRIVATE / f"{trial}-{start}-{end}-{slots}-{cost}-{delay}-{'tick' if ticks is not None else 'm1'}.json"
    result = run(feat.m, plans, Rules(trial == 0, reward, minutes), start, end, cost=cost, slots=slots,
                 ticks=ticks, delay=delay, spread=spread, ledger_file=ledger)
    result.pop("levels")  # A period of zero can be a breakout or a horizontal trigger.
    trades = json.loads(ledger.read_text())
    daily, counts = Counter(), Counter()
    for t in trades:
        day = date_label(t["opened"])
        daily[day] += t["r"]
        counts[day[:7]] += 1
    if trial == 10:
        result["branches"] = {}
        for name, calm in [("pullback", True), ("reversal", False)]:
            group = [t for t in trades if (t["signal"]["atr"] < 2) == calm]
            result["branches"][name] = dict(n=len(group), net_r=round(sum(t["r"] for t in group), 6))
    return dict(result, active_days=len(daily), month_n=counts,
                ex_best_day_r=round(sum(daily.values()) - max(daily.values(), default=0), 6))


def development(bars, indices):
    feat = Features({key: rows[rows["time"] < DEC] for key, rows in bars.items()})
    days = Counter(date_label(d * 86400)[:7] for d in np.unique(feat.m["time"] // 86400))
    rows = []
    for trial in indices:
        plans = feat.signals(trial)
        base, stress = [measure(feat, plans, trial, START, DEC, cost=cost) for cost in (1, 2)]
        eligible = (base["closed"] >= 30 and base["active_days"] >= 15 and base["buy"]["n"] > 0
                    and base["sell"]["n"] > 0 and all(base["month_n"].get(m, 0) >= 5 for m in days))
        score = min(case["month_r"].get(m, 0) / days[m] for case in (base, stress) for m in days)
        row = dict(trial=trial, name=TRIALS[trial][0], eligible=eligible, score=score, base=base, stress=stress)
        rows.append(row)
        print(trial, TRIALS[trial][0], "eligible", eligible, "worst", round(score, 4))
        print("base", {k: base[k] for k in ("closed", "wins", "net_r", "closed_drawdown_r", "month_r", "buy",
                                          "sell", "adds", "exits", "skipped", "ex_best_day_r")})
        print("stress", stress["net_r"], stress["month_r"])
    return rows, days


def selection(rows, days):
    eligible = [r for r in rows if r["trial"] and r["eligible"]]
    if eligible:
        pick = max(eligible, key=lambda r: (r["score"], r["base"]["net_r"], -r["base"]["closed_drawdown_r"]))
    else:
        pick = max(rows[1:], key=lambda r: r["base"]["closed"])
    return dict(plan_sha256=hashlib.sha256((REPORT / "PLAN.md").read_bytes()).hexdigest(),
                selected=pick["trial"], qualified=bool(eligible), days=days, development=rows)


def encode(data):
    return (json.dumps(data, indent=2, allow_nan=False) + "\n").encode("utf-8")


def fixtures(feat, plans, filename):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    data = {tf: [dict(time=int(r["time"]), **{key: float(r[key]) for key in ("open", "high", "low", "close")})
                 for r in rows] for tf, rows in feat.bars.items()}
    frames = [[int(i), int(j), int(k), int(d), asdict(plans[i]) if i in plans else None]
              for i, j, k, d in zip(feat.i, feat.j, feat.k, feat.d)]
    (PRIVATE / filename).write_bytes(encode(dict(bars=data, frames=frames)))


def validate(bars, ticks, audit, selected, export):
    choice = selected["selected"]
    broker = Features(bars)
    earlier, meta = load_transfer()
    transfer = Features(earlier)
    if export:
        fixtures(broker, broker.signals(choice), "confirmation.json")
        fixtures(transfer, transfer.signals(choice), "transfer.json")
    rows = []
    for source, feat, start, end, tape, spread in [
        ("development", broker, START, DEC, None, .22),
        ("december", broker, DEC, END, None, .22),
        ("tick_dates_m1", broker, TICK_START, END, None, .22),
        ("ticks", broker, TICK_START, END, ticks, .22),
        ("transfer", transfer, TRANSFER_START, TRANSFER_END, None, TRANSFER_SPREAD),
    ]:
        for trial in (0, choice):
            plans = feat.signals(trial)
            settings = [(1, 2, 0), (2, 2, 0), (0, 2, 0), (1, 1, 0)]
            if tape is not None:
                settings.extend([(1, 2, 1), (1, 2, 5)])
            for cost, slots, delay in settings:
                case = measure(feat, plans, trial, start, end, cost=cost, slots=slots,
                               ticks=tape, delay=delay, spread=spread)
                if source == "development" and cost in (1, 2) and slots == 2:
                    if case != selected["development"][trial]["base" if cost == 1 else "stress"]:
                        raise ValueError("Later data changed development results")
                print(source, trial, cost, slots, delay, case["closed"], case["net_r"], case["closed_drawdown_r"])
                rows.append(dict(source=source, trial=trial, **case))
    tests = [r for r in rows if r["source"] in ("ticks", "transfer", "december")
             and r["trial"] == choice and r["cost"] and r["slots"] == 2 and not r["delay"]]
    passed = (selected["qualified"] and selected["development"][choice]["base"]["ex_best_day_r"] > 0
              and len(tests) == 6 and all(r["closed"] >= 10 and r["net_r"] > 0 for r in tests))
    return dict(selection_sha256=hashlib.sha256(encode(selected)).hexdigest(), selected=choice,
                passed=passed, broker=audit, transfer=meta, cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=int, nargs="?", choices=range(len(TRIALS)))
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.trial is not None and (args.freeze or args.validate):
        parser.error("Selection and validation require the complete set of trials")
    if args.fixtures and not args.validate:
        parser.error("--fixtures requires --validate")
    bars, ticks, audit = load_inputs()
    if args.trial is not None:
        development(bars, [args.trial])
    else:
        selected = selection(*development(bars, range(len(TRIALS))))
        path = REPORT / "selection.json"
        if args.freeze:
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(encode(selected))
            if path.read_bytes() != encode(selected):
                raise ValueError("Existing selection differs. Preserve this study.")
            print("Selected", selected["selected"], hashlib.sha256(path.read_bytes()).hexdigest())
        if args.validate:
            if not path.exists() or path.read_bytes() != encode(selected):
                raise ValueError("Validation requires exact agreement with frozen development results")
            results = validate(bars, ticks, audit, selected, args.fixtures)
            (REPORT / "validation.json").write_bytes(encode(results))
