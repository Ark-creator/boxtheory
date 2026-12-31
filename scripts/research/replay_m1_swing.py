"""Offline M1 Swing optimization and subsequent chronological checks."""
import argparse
import hashlib
import itertools
import json
import math
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, END, ROOT, START, label
from check_m1_history import TICK_START, date_label, load_inputs
from m1_setups import setups

REPORT = ROOT / "docs/research/m1-swing-2026-12-16"
CHECK_START = label("2026-11-02")


@dataclass(frozen=True)
class Rules:
    slow: bool
    reward: float
    minutes: int


@dataclass
class Position:
    side: int
    entry: float
    stop: float
    target: float
    opened: int
    added: bool

    @property
    def risk(self):
        return abs(self.entry - self.stop)


def prices(plan, close, bid, ask, reward):
    """Return a legal grid bracket or a rejection reason. Use pre-fill quotes."""
    side, atr = plan.side, plan.atr
    if abs(bid - close) > .25 * atr + 1e-9:
        return "drift"
    entry, trigger = (ask, bid) if side == 1 else (bid, ask)

    def grid(value):
        return side * math.floor(side * value / .01 + 1e-9) / 100

    stop = grid(plan.stop)
    risk = side * (entry - stop)
    if risk <= 0 or risk > 3 * atr + 1e-9:
        return "distance"
    if ask - bid > .12 * risk + 1e-9:
        return "spread"
    room = reward * risk
    if plan.obstacle:
        room = min(room, side * (plan.obstacle - entry) - .05 * atr)
    target = grid(entry + side * room)
    if side * (target - entry) + 1e-9 < risk:
        return "obstacle"
    if min(side * (trigger - stop), side * (target - trigger)) + 1e-9 < .20:
        return "bracket"
    return entry, stop, target


def first_exit(pos, bid, ask, timed, low=None, high=None):
    """Process opening gaps, time exits, then M1 extrema or ordered tick hits."""
    side = pos.side
    q = bid if side == 1 else ask
    if low is None:
        hit = (side * (q - pos.stop) <= 0) | (side * (q - pos.target) >= 0)
        if not timed and not hit.any():
            return None
        i = 0 if timed else int(hit.argmax())
        price = float(q[i])
    else:
        i, price = 0, q
    if side * (price - pos.stop) <= 0:
        return i, price, "stop"
    if side * (price - pos.target) >= 0:
        return i, pos.target, "target"
    if timed:
        return 0, price, "time"
    if low is not None:
        if side < 0:
            low, high = round(low + ask - bid, 8), round(high + ask - bid, 8)
        sl, tp = (low <= pos.stop, high >= pos.target) if side == 1 else (high >= pos.stop, low <= pos.target)
        if sl:
            return 1, pos.stop, "tie_stop" if tp else "stop"
        if tp:
            return 1, pos.target, "target"
    return None


class Book:
    def __init__(self, rules, slots, cost):
        self.rules, self.slots = rules, slots
        self.daily_limit = 8
        self.slip, self.fee = .10 * cost, .07 * cost
        self.active, self.ledger = [], []
        self.skips = Counter()
        self.day = None
        self.last_entry = self.last_exit = -math.inf

    def step(self, minute, bid, ask, plan, close, *, low=None, high=None, attempt=0):
        """Visit a single M1 interval. An attempt occurs between opening and later exits."""
        day = minute // 86400
        if day != self.day:
            if self.active:
                raise ValueError("Unexpected overnight position")
            self.day, self.entries, self.losses = day, 0, 0
        minute_bar = low is not None
        if minute_bar:
            b, a = bid, ask
        elif attempt is not None:
            b, a = float(bid[attempt]), float(ask[attempt])
        exits = []
        for pos in self.active:
            due = minute >= pos.opened + 60 * self.rules.minutes or minute % 86400 >= 19 * 3600 + 1800
            result = first_exit(pos, bid, ask, due, low, high)
            if result:
                exits.append((*result, pos))
        later = []
        for event in sorted(exits, key=lambda e: e[0]):
            if attempt is None or event[0] <= attempt:
                self.finish(minute, event)
            else:
                later.append(event)
        if plan:
            if attempt is None:
                self.skips["expired"] += 1
            else:
                reason = self.enter(minute, plan, close, b, a)
                if reason:
                    self.skips[reason] += 1
                else:
                    pos = self.active[-1]
                    hit = (first_exit(pos, b, a, False, low, high) if minute_bar else
                           first_exit(pos, bid[attempt:], ask[attempt:], False))
                    if hit:
                        later.append((hit[0] + attempt, hit[1], hit[2], pos))
        for event in sorted(later, key=lambda e: e[0]):
            self.finish(minute, event)

    def entry_guard(self, minute, plan, bid, ask):
        if self.rules.slow and plan.period < 100 and not plan.confluence:
            return "fast_only"
        if self.losses >= 3 or self.entries >= self.daily_limit:
            return "daily"
        if minute == self.last_exit or minute - self.last_entry < 180:
            return "spacing"
        if len(self.active) >= self.slots:
            return "full"
        for p in self.active:
            mark = bid if p.side == 1 else ask
            if p.side != plan.side or p.side * (mark - p.entry) + 1e-9 < .25 * p.risk:
                return "no_add"

    def enter(self, minute, plan, close, bid, ask):
        reason = self.entry_guard(minute, plan, bid, ask)
        if reason:
            return reason
        quote = prices(plan, close, bid, ask, self.rules.reward)
        if isinstance(quote, str):
            return quote
        entry, sl, tp = quote
        self.active.append(Position(plan.side, entry + plan.side * self.slip, sl, tp, minute, bool(self.active)))
        self.entries += 1
        self.last_entry = minute

    def finish(self, minute, event):
        _, price, reason, p = event
        net = (p.side * (price - p.entry) - self.slip - self.fee) / p.risk
        self.ledger.append(dict(opened=p.opened, closed=minute, side=p.side, added=p.added,
                                entry=p.entry, sl=p.stop, tp=p.target, exit=price-p.side*self.slip,
                                reason=reason, r=net))
        self.losses += int(net < 0)
        self.active.remove(p)
        self.last_exit = minute


def stats(ledger):
    pnl, peak, dd = 0., 0., 0.
    for row in ledger:
        pnl += row["r"]
        peak = max(peak, pnl)
        dd = max(dd, peak - pnl)
    gain = sum(max(row["r"], 0.) for row in ledger)
    loss = sum(max(-row["r"], 0.) for row in ledger)
    return dict(closed=len(ledger), wins=sum(row["r"] > 0 for row in ledger), net_r=round(pnl, 6),
                closed_drawdown_r=round(dd, 6), profit_factor=round(gain / loss, 5) if loss else None)


def run(m, plans, rules, start, end, *, cost=1, slots=2, ticks=None, delay=0, spread=.22, ledger_file=None):
    book = Book(rules, slots, cost)
    times = m["time"]
    lo, hi = np.searchsorted(times, [start, end])
    if ticks is not None:
        boundaries = np.searchsorted(ticks["time_msc"], np.r_[times[lo:hi], end] * 1000)
    signals = 0
    for i in range(lo, hi):
        plan = plans.get(i)
        if not plan and not book.active:
            continue
        signals += int(plan is not None)
        minute, close = int(times[i]), float(m["close"][i - 1])
        if ticks is None:
            bid = float(m["open"][i])
            book.step(minute, bid, round(bid + spread, 8), plan, close,
                      low=float(m["low"][i]), high=float(m["high"][i]))
        else:
            chunk = ticks[boundaries[i - lo]:boundaries[i - lo + 1]]
            q = int(chunk["time_msc"].searchsorted((minute + delay) * 1000))
            if q == len(chunk) or chunk["time_msc"][q] >= (minute + 10) * 1000:
                q = None
            book.step(minute, chunk["bid"], chunk["ask"], plan, close, attempt=q)
    rows = book.ledger
    if book.active or len(rows) + sum(book.skips.values()) != signals:
        raise ValueError("Unresolved position or unaccounted signal")
    months = Counter()
    for row in rows:
        months[date_label(row["closed"])[:7]] += row["r"]
    groups = {}
    for key, value in [("buy", 1), ("sell", -1), ("adds", 0)]:
        subset = [r for r in rows if (r["side"] == value if value else r["added"])]
        groups[key] = dict(n=len(subset), net_r=round(sum(r["r"] for r in subset), 6))
    if ledger_file:
        # Keep trade-level prices private. Report the contributing level types
        # descriptively only. These groups are never used to choose parameters.
        levels = {}
        for row in rows:
            plan = plans[int(times.searchsorted(row["opened"]))]
            row["signal"] = asdict(plan)
            key = f"SMA{plan.period}" if plan.period else "horizontal"
            if plan.period and plan.confluence:
                key += "+horizontal"
            levels.setdefault(key, []).append(row)
        ledger_file.write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n", newline="\n")
        groups["levels"] = {key: dict(n=len(bucket), net_r=round(sum(r["r"] for r in bucket), 6))
                            for key, bucket in sorted(levels.items())}
        groups["median_atr"] = round(float(np.median([r["signal"]["atr"] for r in rows])), 4) if rows else None
    return dict(**asdict(rules), slots=slots, cost=cost, delay=delay, spread=spread if ticks is None else "observed",
                signals=signals, **stats(rows), **groups, skipped=book.skips,
                month_r={k: round(v, 6) for k, v in months.items()}, exits=Counter(r["reason"] for r in rows))


def study(fixtures):
    bars, ticks, audit = load_inputs()
    m = bars["M1"]
    plans = setups(bars, DATA / "frames.json" if fixtures else None)
    training = []
    for args in itertools.product((False, True), (1.5, 2.), (15, 30)):
        rules = Rules(*args)
        for slots in (2, 1):
            training.append(run(m, plans, rules, START, CHECK_START, slots=slots))
    days = Counter(date_label(d * 86400)[:7] for d in np.unique(m["time"][m["time"] < CHECK_START] // 86400))

    def rank(case):
        daily = [case["month_r"].get(month, 0) / count for month, count in days.items()]
        return min(daily), -case["closed_drawdown_r"]

    winner = max((case for case in training if case["slots"] == 2 and case["closed"] >= 30), key=rank)
    selected = Rules(winner["slow"], winner["reward"], winner["minutes"])
    print("Development selection", selected, "days", days, flush=True)
    checks = []
    for name, start, end, tape in [("development", START, CHECK_START, None),
                                    ("later", CHECK_START, TICK_START, None),
                                    ("last_m1", TICK_START, END, None),
                                    ("last_ticks", TICK_START, END, ticks)]:
        for slots in (2, 1):
            tests = [(1, 0), (2, 0), (0, 0)]
            if tape is not None:
                tests.extend([(1, 1), (1, 5)])
            for cost, delay in tests:
                ledger = DATA / (name + "-trades.json") if slots == 2 and cost == 1 and not delay else None
                result = run(m, plans, selected, start, end, cost=cost, slots=slots, ticks=tape, delay=delay,
                             ledger_file=ledger)
                checks.append(dict(period=name, **result))
                print(name, slots, cost, delay, result["closed"], result["net_r"], result["closed_drawdown_r"])
    return dict(plan_sha256=hashlib.sha256((REPORT / "PLAN.md").read_bytes()).hexdigest(),
                audit=audit, training_days=days, training=training, selected=asdict(selected), checks=checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", action="store_true", help="Export MQL signal parity fixtures privately")
    result = study(parser.parse_args().fixtures)
    (REPORT / "results.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", newline="\n")
