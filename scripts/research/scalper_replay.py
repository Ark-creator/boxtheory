"""Offline replay of GoldLogic V2. Requires private captures, PHP and NumPy."""
import hashlib
import json
import math
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

# The project's embedded Windows interpreter omits the script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_scalper_mt5 import DATA, DAY, END, ROOT, START, SYMBOL, epoch, iso


REPORT = ROOT / "docs/research/scalper-mt5-2026-12-16"
TICK_START = epoch("2026-12-04")
TICK_END = epoch("2026-12-16") - 2 * 3600  # last covered broker date ends 22:00 UTC
VARIANTS = ("reference", "time_exit", "entry_limits")
FIELDS = ("open", "high", "low", "close")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def check_ohlc(times, prices, period, bars):
    """Check that the finer observations reproduce every coarser candle."""
    opens, indices = np.unique(times // period * period, return_index=True)
    check(np.array_equal(opens, bars["time"]), "Missing, extra or unordered buckets")
    values = (prices["open"][indices], np.maximum.reduceat(prices["high"], indices),
              np.minimum.reduceat(prices["low"], indices), prices["close"][np.r_[indices[1:], len(times)] - 1])
    for key, values_at_period in zip(FIELDS, values):
        check(np.array_equal(values_at_period, bars[key]), f"Inconsistent {key} prices")


def load_history():
    paths = [DATA / name for name in ("spec.json", "m1.npy", "m5.npy")]
    spec = json.loads(paths[0].read_text())
    check(spec["symbol"] == SYMBOL and spec["grid"] > 0 and spec["minimum_distance"] >= 0,
          "Missing or incorrect symbol specification")
    m1, m5 = [np.load(path, allow_pickle=False) for path in paths[1:]]
    check(np.all(np.diff(m1["time"]) > 0) and np.all(m1["time"] % 60 == 0), "Invalid M1 clock")
    check(m1["time"][0] < START - 203 * 300 and m1["time"][-1] >= END + 3 * 3600 - 60,
          "Missing study warmup or end")
    check_ohlc(m1["time"], m1, 300, m5)
    # Require all weekday entry minutes. Overnight closures and shortened
    # sessions outside the entry window remain gaps, never interpolated.
    minutes = np.arange(START, END, 60)
    required = ((minutes // DAY + 3) % 7 < 5) & (minutes % DAY >= 7 * 3600) & (minutes % DAY < 17 * 3600)
    check(np.isin(minutes[required] + 7200, m1["time"]).all(), "Missing study entry minutes")
    paths.extend(DATA / (iso(t)[:10] + ".npy") for t in range(TICK_START, END, DAY))
    ticks = np.concatenate([np.load(p, allow_pickle=False) for p in paths[3:]])
    bid, ask, times = ticks["bid"], ticks["ask"], ticks["time_msc"]
    check(np.all(np.diff(times) >= 0) and np.all((ask >= bid) & (bid > 0) & np.isfinite(ask)),
          "Invalid or unordered ticks")
    covered = m1[(m1["time"] >= TICK_START) & (m1["time"] < END)]
    check_ohlc(times // 1000, dict.fromkeys(FIELDS, bid), 60, covered)
    digest = hashlib.sha256()
    for path in paths:
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    def study_rows(rows):
        return int(np.count_nonzero((rows["time"] >= START + 7200) & (rows["time"] < END + 7200)))

    coverage = dict(input_sha256=digest.hexdigest(), m1=len(m1), m5=len(m5),
                    evaluation_m1=study_rows(m1), evaluation_m5=study_rows(m5),
                    tick_minutes=len(covered), ticks=len(ticks), weekday_entry_minutes=int(required.sum()),
                    tick_spread_min_median_max=np.quantile(ask - bid, [0, .5, 1]).round(5).tolist(),
                    first_tick_utc=iso(times[0] / 1000 - 7200), last_tick_utc=iso(times[-1] / 1000 - 7200))
    return spec, m1, m5, ticks, coverage


def plans_for(m5, offset):
    rows = [dict(time=int(row["time"]) - offset, **{f: float(row[f]) for f in FIELDS})
            for row in m5 if row["time"] - offset + 300 <= END]
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        path = Path(tmp) / "candles.json"
        path.write_text(json.dumps(rows, allow_nan=False))
        result = subprocess.check_output(["php", "scripts/research/mt5_v2_plans.php", str(path)], cwd=ROOT)
    return json.loads(result)


@dataclass
class Tape:
    # All times in UTC milliseconds. Tick observations have no intrabar range.
    time: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    low: np.ndarray | None = None
    high: np.ndarray | None = None
    spread: float = 0

    @classmethod
    def minutes(cls, bars, offset, spread, start=START, end=END):
        rows = bars[(bars["time"] >= start + offset) & (bars["time"] < end + offset)]
        return cls((rows["time"] - offset) * 1000, rows["open"], np.round(rows["open"] + spread, 8),
                   rows["low"], rows["high"], spread)

    def exit(self, first, side, sl, tp, timed):
        # Find the earliest touched level. A time exit uses the first eligible
        # open/tick, so that minute's later high/low cannot change the outcome.
        deadline = self.time[first] + 3600000
        due = int(self.time.searchsorted(deadline)) if timed else len(self.time)
        quotes = self.bid if side == 1 else self.ask
        for begin in range(first, due, 100000):
            part = slice(begin, min(begin + 100000, due))
            if self.low is None:
                low = high = quotes[part]
            elif side == 1:
                low, high = self.low[part], self.high[part]
            else:
                low = np.round(self.low[part] + self.spread, 8)
                high = np.round(self.high[part] + self.spread, 8)
            stop, target = (low <= sl, high >= tp) if side == 1 else (high >= sl, low <= tp)
            hits = stop | target
            if not hits.any():
                continue
            j = int(hits.argmax())
            i = begin + j
            price = float(quotes[i])
            if side * (price - sl) <= 0:
                return i, price, "stop"
            if side * (price - tp) >= 0:
                return i, tp, "target"
            if stop[j]:
                return i, sl, "tie_stop" if target[j] else "stop"
            return i, tp, "target"
        if due < len(quotes):
            price = float(quotes[due])
            if side * (price - sl) <= 0:
                return due, price, "stop"
            if side * (price - tp) >= 0:
                return due, tp, "target"
            return due, price, "time"
        return None, None, "open"


def bracket(plan, bid, ask, spec, slip):
    side = plan["side"]
    quote, trigger = (ask, bid) if side == 1 else (bid, ask)
    risk = side * (plan["entry"] - plan["stop"])
    if abs(quote - plan["entry"]) > 0.1 * risk:
        return "drift"
    grid = spec["grid"]
    # As in GLBuildRequest, round the stop outward and the target inward.
    sl, tp = (round(side * math.floor(side * plan[key] / grid + 1e-9) * grid, 8)
              for key in ("stop", "target"))
    distance = min(side * (trigger - sl), side * (tp - trigger))
    entry = quote + side * slip
    if (distance <= 0 or distance + 1e-9 < spec["minimum_distance"] or
            side * (quote - sl) <= 0 or side * (tp - entry) <= 0):
        return "bracket"
    return entry, sl, tp


def replay(tape, plans, spec, variant, cost=1, delay=0):
    check(variant in VARIANTS and cost >= 0 and delay >= 0, "Invalid replay settings")
    check(all(a["decision"] < b["decision"] for a, b in zip(plans, plans[1:])), "Unordered decisions")
    slip, fee = .10 * cost, .07 * cost
    daily, rejected, trades = Counter(), Counter(), []
    last_exit = -math.inf
    for plan in plans:
        decision = plan["decision"] * 1000
        i = int(tape.time.searchsorted(decision + 1000 * delay))
        if i == len(tape.time) or tape.time[i] >= decision + 180000:
            rejected["expired"] += 1
            continue
        when = int(tape.time[i])
        if when <= last_exit:
            rejected["busy"] += 1
            continue
        day = when // (DAY * 1000)
        bid, ask = float(tape.bid[i]), float(tape.ask[i])
        if variant == "entry_limits":
            if when - last_exit < 1800000:
                rejected["cooldown"] += 1
                continue
            if daily[day] >= 3:
                rejected["daily"] += 1
                continue
            if ask - bid > .05 * abs(plan["entry"] - plan["stop"]) + 1e-9:
                rejected["spread"] += 1
                continue
        request = bracket(plan, bid, ask, spec, slip)
        if isinstance(request, str):
            rejected[request] += 1
            continue
        entry, sl, tp = request
        side = plan["side"]
        daily[day] += 1
        j, price, reason = tape.exit(i, side, sl, tp, variant == "time_exit")
        last_exit = int(tape.time[j]) if j is not None else math.inf
        r = None if j is None else (side * (price - entry) - slip - fee) / abs(entry - sl)
        trades.append(dict(entry_ms=when, side=side, exit_ms=last_exit if j is not None else None,
                           reason=reason, net_r=r))
    check(len(trades) + sum(rejected.values()) == len(plans), "Unaccounted signal")
    return trades, rejected


def summarize(trades, rejected):
    closed = [t for t in trades if t["exit_ms"] is not None]
    r = np.array([t["net_r"] for t in closed])
    pnl = np.r_[0., np.cumsum(r)]
    loss = -r[r < 0].sum()
    duration = [(t["exit_ms"] - t["entry_ms"]) / 60000 for t in closed]
    monthly, weekly = Counter(), Counter()
    streak = longest = 0
    for trade in closed:
        exit_date = datetime.fromtimestamp(trade["exit_ms"] / 1000, timezone.utc)
        monthly[exit_date.strftime("%Y-%m")] += trade["net_r"]
        weekly[exit_date.strftime("%G-W%V")] += trade["net_r"]
        streak = streak + 1 if trade["net_r"] < 0 else 0
        longest = max(longest, streak)
    return dict(closed=len(closed), open=len(trades) - len(closed), wins=int((r > 0).sum()),
                win_pct=round(100 * float((r > 0).mean()), 2) if len(r) else None,
                net_r=round(float(pnl[-1]), 5), by_exit_month_r={k: round(v, 5) for k, v in monthly.items()},
                by_exit_week_r={k: round(v, 5) for k, v in weekly.items()}, longest_losing_streak=longest,
                profit_factor=round(float(r[r > 0].sum() / loss), 4) if loss else None,
                max_closed_drawdown_r=round(float((np.maximum.accumulate(pnl) - pnl).max()), 5),
                closed_hours=round(sum(duration) / 60, 2),
                median_minutes=round(float(np.median(duration)), 2) if duration else None,
                max_minutes=round(max(duration), 2) if duration else None,
                crossed_utc_midnight=sum(t["entry_ms"] // 86400000 != t["exit_ms"] // 86400000 for t in closed),
                exits=Counter(t["reason"] for t in closed), skipped=rejected)


def main():
    spec, m1, m5, ticks, coverage = load_history()
    check(coverage["tick_spread_min_median_max"] == [.21, .22, .29], "Changed spread sample")
    cases = []

    def compare(source, tape, plans, offset=2, cost=1, delay=0):
        for variant in VARIANTS:
            trades, skipped = replay(tape, plans, spec, variant, cost, delay)
            case = dict(source=source, variant=variant, offset_hours=offset, cost_multiplier=cost,
                        delay_seconds=delay, signals=len(plans), **summarize(trades, skipped))
            cases.append(case)
            print(source, variant, offset, cost, delay, case["closed"], case["net_r"], case["max_closed_drawdown_r"])

    for hours in (2, 1, 3):
        plans = [p for p in plans_for(m5, hours * 3600) if START <= p["decision"] < END]
        minute = Tape.minutes(m1, hours * 3600, .22)
        compare("m1", minute, plans, hours)
        if hours != 2:
            continue
        subset = [p for p in plans if TICK_START <= p["decision"] < TICK_END]
        sample = ticks[(ticks["time_msc"] >= (TICK_START + 7200) * 1000)
                       & (ticks["time_msc"] < (TICK_END + 7200) * 1000)]
        coverage["evaluation_ticks"] = len(sample)
        tick = Tape(sample["time_msc"] - 7200000, sample["bid"], sample["ask"])
        compare("ticks", tick, subset)
        compare("m1_same_dates", Tape.minutes(m1, 7200, .22, TICK_START, TICK_END), subset)
        compare("m1_wide", Tape.minutes(m1, 7200, .29), plans)
        for cost in (0, 2):
            compare("m1", minute, plans, cost=cost)
            compare("ticks", tick, subset, cost=cost)
        for delay in (60, 120):
            compare("m1", minute, plans, delay=delay)
        for delay in (1, 5, 60, 120):
            compare("ticks", tick, subset, delay=delay)

    output = dict(plan_sha256=hashlib.sha256((REPORT / "PLAN.md").read_text(encoding="utf-8").encode()).hexdigest(),
                  coverage=coverage, spec=spec, cases=cases)
    (REPORT / "results.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", newline="\n")


if __name__ == "__main__":
    main()
