"""Verify archived M1 Swing inputs offline. Keep broker calendar labels unchanged."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, END, START, SYMBOL, label

DAY = 86400
TICKS = DATA.parent / "scalper-mt5-2026-12-16"
TICK_START = label("2026-12-04")
WARMUP = label("2026-08-24")
PERIOD = {"M1": 60, "H1": 3600, "H4": 14400, "D1": DAY}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def date_label(seconds):
    return datetime.fromtimestamp(int(seconds), timezone.utc).date().isoformat()


def validate_bars(frame, rows):
    t = rows["time"]
    start = START if frame == "M1" else WARMUP
    require(t.dtype.kind == "i" and len(t) and t[0] >= start and t[-1] < END and
            np.all(t % PERIOD[frame] == 0) and np.all(t[1:] > t[:-1]), f"{frame} clock")
    for key in ("open", "high", "low", "close"):
        x = rows[key]
        require(np.all(np.isfinite(x) & (x > 0) & (x >= rows["low"]) & (x <= rows["high"])),
                f"{frame} {key} invalid")
    require(np.all(rows["tick_volume"] > 0), f"{frame} empty bar")


def reconcile(source, target, times, period, bars, bid=None):
    """Reproduce aggregate times, OHLC and tick volume from a finer capture."""
    buckets = times // period * period
    first = np.flatnonzero(np.r_[True, buckets[1:] != buckets[:-1]])
    last = np.r_[first[1:], len(times)] - 1
    require(np.array_equal(buckets[first], target["time"]), f"{source} bucket mismatch")
    if bid is None:
        opens, highs, lows, closes, volumes = (bars[k] for k in ("open", "high", "low", "close", "tick_volume"))
    else:
        opens = highs = lows = closes = bid
        # This broker's bid chart counts the first bid and later bid changes
        # within a minute. Ask-only updates remain in the execution tape.
        volumes = np.r_[True, bid[1:] != bid[:-1]]
        volumes[first] = True
    reconstructed = dict(open=opens[first], high=np.maximum.reduceat(highs, first),
                         low=np.minimum.reduceat(lows, first), close=closes[last],
                         tick_volume=np.add.reduceat(volumes, first))
    for name, values in reconstructed.items():
        require(np.array_equal(values, target[name]), f"{source} {name} mismatch")
    return len(first)


def load_inputs():
    digest = hashlib.sha256()

    def load(path):
        digest.update(path.name.encode())
        with path.open("rb") as stream:
            while chunk := stream.read(1 << 20):
                digest.update(chunk)
            stream.seek(0)
            return np.load(stream, allow_pickle=False)

    bars = {key: load(DATA / (key + ".npy")) for key in PERIOD}
    for frame, rows in bars.items():
        validate_bars(frame, rows)
    # Verify the extra H1 warmup against H4 and D1 as well.
    for frame in ("H4", "D1"):
        reconcile("H1 to " + frame, bars[frame], bars["H1"]["time"], PERIOD[frame], bars["H1"])
    require((bars["H1"]["time"] < START).sum() >= 50 and (bars["H4"]["time"] < START).sum() >= 25,
            "Insufficient higher-timeframe warmup")
    m1 = bars["M1"]
    t = m1["time"]
    matches = {}
    for frame in ("H1", "H4", "D1"):
        common = bars[frame][bars[frame]["time"] >= START]
        matches[frame] = reconcile("M1 to " + frame, common, t, PERIOD[frame], m1)
    # Include the 200 completed minutes needed at 09:00, every decision
    # minute, and coverage through the 19:30 end-of-session exit.
    dates = np.arange(START, END, DAY)
    weekdays = dates[(dates // DAY + 3) % 7 < 5]
    required = weekdays[:, None] + np.arange(9 * 60 - 200, 19 * 60 + 31) * 60
    require(np.isin(required, t).all(), "Missing warmup, entry or exit minutes")
    days, counts = np.unique(t // DAY, return_counts=True)
    require(np.array_equal(days * DAY, weekdays), "Unexpected broker trading date")
    require(np.all((np.diff(t) == 60) | (np.diff(t // DAY) > 0)), "Missing intraday M1")

    parts = []
    for day in range(TICK_START, END, DAY):
        quotes = load(TICKS / (date_label(day) + ".npy"))
        times = quotes["time_msc"]
        require(times.dtype.kind == "i" and np.all(times // (DAY * 1000) == day // DAY), "Wrong tick day")
        parts.append(quotes)
    ticks = np.concatenate(parts)
    times, bid, ask = ticks["time_msc"], ticks["bid"], ticks["ask"]
    require(len(times) and np.all(times[1:] > times[:-1]), "Unordered or duplicate tick timestamp")
    require(np.all(np.isfinite(bid) & np.isfinite(ask) & (bid > 0) & (ask >= bid)), "Invalid quote")
    tick_minutes = reconcile("Ticks to M1", m1[t >= TICK_START], times // 1000, 60, None, bid)
    intraday = np.diff(times // (DAY * 1000)) == 0
    audit = dict(symbol=SYMBOL, input_sha256=digest.hexdigest(),
                 clock="MT5 broker calendar labels, bar seconds and tick milliseconds, no UTC shift",
                 bar_counts={key: len(rows) for key, rows in bars.items()},
                 matched_ohlc_and_tick_volume_from_m1=matches,
                 weekdays=len(days), entry_minutes=len(days) * 600,
                 intraday_missing_minutes=0, interday_gaps=len(days) - 1,
                 shortened_days=[date_label(d * DAY) for d, n in zip(days, counts) if n < 1377],
                 tick_start=date_label(TICK_START), tick_end_exclusive=date_label(END),
                 ticks=len(ticks), matched_m1_from_ticks=tick_minutes,
                 tick_max_intraday_gap_ms=int(np.diff(times)[intraday].max()))
    return bars, ticks, audit


if __name__ == "__main__":
    print(json.dumps(load_inputs()[2], indent=2))
