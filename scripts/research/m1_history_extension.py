"""Verify an offline, pinned XAUUSD-STDc minute archive. Never launch or log in to MT5.

--capture reads one specific local broker cache once. Its block layout is
empirical and restricted to that exact snapshot. Normal runs use only the
private NumPy archive and the reference SDK exports.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, SYMBOL, label
from check_m1_history import DAY, PERIOD, date_label, load_inputs, require
from m1_extra_day import append_day

EXT_START = label("2026-02-02")
EXT_END = label("2026-12-23")  # Last block stops at 06:38, before any entries.
CACHE = DATA.parent / "m1-evidence-2026-12-26" / "complete_sessions.npy"
SOURCE_SHA256 = "7dbef3512afa0835e7cae4a0416dbfb8814cfac8fb50e4fcaa41e0af53f8115c"
M1_SHA256 = "65f6a228f1b468f8bc7bddaab9fe1032812aebbe9a88acfb867832972f80728c"
DTYPE = np.dtype([("time", "<i8"), ("open", "<f8"), ("high", "<f8"),
                  ("low", "<f8"), ("close", "<f8"), ("tick_volume", "<u8"),
                  ("spread", "<i4"), ("real_volume", "<u8")])


def aggregate(m, seconds):
    """Align candles to broker clock boundaries. The recorded spread is the minimum."""
    bucket = m["time"] // seconds * seconds
    first = np.flatnonzero(np.r_[True, np.diff(bucket) != 0])
    last = np.r_[first[1:], len(m)] - 1
    bars = np.empty(len(first), dtype=DTYPE)
    bars["time"] = bucket[first]
    bars["open"], bars["close"] = m["open"][first], m["close"][last]
    for key, op in (("high", np.maximum), ("low", np.minimum), ("spread", np.minimum),
                    ("tick_volume", np.add), ("real_volume", np.add)):
        bars[key] = op.reduceat(m[key], first)
    return bars


def extract(raw):
    require(hashlib.sha256(raw).hexdigest() == SOURCE_SHA256, "Unrecognized cache snapshot")
    offset = 15144
    marker = struct.pack("<H", 129) + SYMBOL.encode("utf-16le") + bytes(2)
    summaries, parts = [], []
    while offset < len(raw):
        require(raw.startswith(marker, offset), "Unexpected symbol or block header")
        size, duplicate, _, count = struct.unpack_from("<IIII", raw, offset + 72)
        require(size == duplicate == count * DTYPE.itemsize and 0 < count <= 1440, "Invalid block size")
        # A 129-byte header and one midnight D1 summary precede the M1 payload.
        block = np.frombuffer(raw, dtype=DTYPE, count=count + 1, offset=offset + 129)
        day = int(block["time"][0])
        times = block["time"][1:]
        require(day % DAY == 0 and day < times[0] <= times[-1] < day + DAY and
                np.all(np.diff(times) == 60), "Broken minute sequence in block")
        summaries.append(block[:1])
        parts.append(block[1:])
        offset += 129 + DTYPE.itemsize + size
    require(offset == len(raw) and len(parts) == 253, "Incomplete year blocks")
    minutes = np.sort(np.concatenate(parts), order="time")
    daily = np.sort(np.concatenate(summaries), order="time")
    require(np.array_equal(aggregate(minutes, DAY), daily), "Embedded day totals disagree")
    require(minutes["time"][-1] == EXT_END + 398 * 60, "Unexpected partial day")
    return minutes[minutes["time"] < EXT_END]


def verify(m):
    require(m.dtype == DTYPE and m.ndim == 1 and hashlib.sha256(m.tobytes()).hexdigest() == M1_SHA256,
            "Pinned minute data changed")
    t = m["time"]
    require(np.all(t % 60 == 0) and np.all(np.diff(t) > 0) and np.all(m["tick_volume"] > 0)
            and np.all(m["spread"] > 0), "Invalid clock, volume or spread")
    for key in ("open", "high", "low", "close"):
        p = m[key]
        require(np.all(np.isfinite(p) & (p >= m["low"]) & (p <= m["high"]) & (p > 0))
                and np.all(abs(100 * p - np.rint(100 * p)) < 1e-7), f"Invalid {key} or price grid")
    days, first = np.unique(t // DAY * DAY, return_index=True)
    last = np.r_[first[1:], len(m)] - 1
    dates = np.arange(label("2026-01-02"), EXT_END, DAY)
    expected = dates[((dates // DAY + 3) % 7 < 5) & (dates != label("2026-04-03"))]
    required = days[:, None] + 60 * np.arange(9 * 60 - 201, 19 * 60 + 31)
    require(np.array_equal(days, expected) and np.isin(required, t).all(), "Incomplete study window")
    require(np.all((np.diff(t) == 60) | (np.diff(t // DAY) > 0)), "Missing intraday minute")
    bars = {tf: aggregate(m, PERIOD[tf]) for tf in ("H1", "H4", "D1")}
    bars["M1"] = m[t >= EXT_START]
    previous, _ = append_day(load_inputs()[0])
    matches = {}
    for tf, sdk in previous.items():
        available = bars[tf]
        same = available[(available["time"] >= sdk["time"][0]) & (available["time"] < label("2026-12-17"))]
        require(np.array_equal(same, sdk), f"{tf} mismatch against SDK export")
        matches[tf] = len(sdk)
    study = days[days >= EXT_START]
    audit = dict(symbol=SYMBOL, source="Offline 2026 broker history, unchanged broker calendar labels",
                 source_sha256=SOURCE_SHA256, complete_m1_sha256=M1_SHA256,
                 embedded_daily_summaries_matched=253, sdk_all_fields_matched=matches,
                 start=date_label(EXT_START), end_exclusive=date_label(EXT_END),
                 warmup_start=date_label(days[0]), warmup_days=len(days)-len(study),
                 warmup_minutes=len(m)-len(bars["M1"]), bar_counts={key: len(a) for key, a in bars.items()},
                 trading_days=len(study), decision_minutes=len(study)*600,
                 coverage="05:39 through 19:30 present every included day",
                 absent_weekdays=["2026-04-03"], excluded_incomplete={"2026-12-23": "ends at 06:38"},
                 late_opens=[date_label(x) for x in t[first] if x % DAY > 3600],
                 shortened_days=[date_label(x) for x in t[last] if x % DAY < 1436 * 60],
                 intraday_missing_minutes=0)
    return bars, audit


def capture():
    if CACHE.exists():
        raise FileExistsError(CACHE)
    root = Path(os.environ["APPDATA"]) / "MetaQuotes/Terminal"
    path = next(root.glob(f"*/bases/*/history/{SYMBOL}/2026.hcc"))
    minutes = extract(path.read_bytes())
    verify(minutes)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with CACHE.open("xb") as stream:
        np.save(stream, minutes, allow_pickle=False)


def load_extension():
    return verify(np.load(CACHE, allow_pickle=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Pin the local 2026 snapshot once")
    if parser.parse_args().capture:
        capture()
    print(json.dumps(load_extension()[1], indent=2))
