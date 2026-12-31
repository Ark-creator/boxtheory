"""Earlier cross-provider check on the archived Twelve Data XAU/USD minutes.

All output times are UTC+3 calendar labels, in seconds. Higher timeframes
include June warmup. M1 starts in July so the first eligible decision already
has enough hourly history. There are no observed ticks or volume on this feed.
"""
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, label
from check_m1_history import DAY, PERIOD, date_label, require

ARCHIVE = DATA.parent / "external-validation/twelvedata-jun-aug-2026-m1.json"
# Normalized input pinned in scalper-upgrade-2026-11-02/external-validation-results.json.
SHA256 = "e480f68a79dda7b7e2597a4168a4258a450d2836d3edb3260158861a724b3e35"
WARMUP = label("2026-06-01")
TRANSFER_START = label("2026-07-01")
TRANSFER_END = label("2026-09-01")
TRANSFER_SPREAD = .37
OFFSET = 3 * 3600
FIELDS = ("open", "high", "low", "close")
DTYPE = np.dtype([("time", "i8")] + [(key, "f8") for key in FIELDS])


def _aggregate(m1, seconds):
    """Keep broker bucket opens. A bar is available only at open + seconds."""
    buckets = m1["time"] // seconds * seconds
    first = np.flatnonzero(np.r_[True, buckets[1:] != buckets[:-1]])
    last = np.r_[first[1:], len(buckets)] - 1
    bars = np.empty(len(first), dtype=DTYPE)
    bars["time"] = buckets[first]
    bars["open"], bars["close"] = m1["open"][first], m1["close"][last]
    bars["high"] = np.maximum.reduceat(m1["high"], first)
    bars["low"] = np.minimum.reduceat(m1["low"], first)
    # The daily break occupies 00:00–01:00, inside the first H4 and D1 buckets.
    expected = seconds // 60 - 60 * (bars["time"] % DAY == 0)
    require(np.array_equal(last - first + 1, expected), "Incomplete higher-timeframe candle")
    return bars


def load_transfer():
    raw = ARCHIVE.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SHA256, "The frozen provider history changed")
    data = json.loads(raw)
    p = data["provenance"]
    require(data["source"] == "twelvedata_history" and data["symbol"] == "XAUUSD"
            and p["requested_timezone"] == "UTC" and p["interval"] == "1min"
            and p["spread_assumption_usd"] == TRANSFER_SPREAD and p["spread_is_observed_history"] is False,
            "Unexpected provider or quote convention")
    rows = data["m1"]

    def minute(row):
        when = datetime.fromisoformat(row["timestamp"])
        require(when.utcoffset() == timedelta(0) and not (when.second or when.microsecond), "Invalid UTC minute")
        return (int(when.timestamp()), *(row[key] for key in FIELDS))

    minutes = np.fromiter(map(minute, rows), dtype=DTYPE, count=len(rows))
    utc = minutes["time"]
    require(np.array_equal(utc, np.arange(label("2026-05-29"), TRANSFER_END, 60)), "Broken archive clock")
    for key in FIELDS:
        value = minutes[key]
        require(np.all(np.isfinite(value) & (value > 0) & (value >= minutes["low"]) & (value <= minutes["high"])),
                f"Invalid provider {key}")

    # New York is UTC-4 over this entire fixed interval. Trading runs from
    # Sunday 18:00 to Friday 17:00 NY, except for the daily 17:00–18:00 break.
    ny = utc - 4 * 3600
    weekday, hour = (ny // DAY + 3) % 7, ny % DAY // 3600
    active = ((weekday < 4) & (hour != 17)) | ((weekday == 4) & (hour < 17)) | ((weekday == 6) & (hour >= 18))
    inside = (utc + OFFSET >= WARMUP) & (utc + OFFSET < TRANSFER_END)
    m1 = minutes[inside & active]
    m1["time"] += OFFSET
    days = np.arange(WARMUP, TRANSFER_END, DAY)
    days = days[(days // DAY + 3) % 7 < 5]
    complete = days[:, None] + np.arange(3600, DAY, 60)
    require(np.array_equal(m1["time"], complete.ravel()), "Incomplete or unexpected broker-label session")

    bars = {"M1": m1[m1["time"] >= TRANSFER_START]}
    for tf, minimum in (("H1", 50), ("H4", 25), ("D1", 1)):
        bars[tf] = _aggregate(m1, PERIOD[tf])
        end = bars[tf]["time"] + PERIOD[tf]
        require((end <= TRANSFER_START).sum() >= minimum and end[-1] <= TRANSFER_END,
                f"Invalid {tf} warmup or end")
    count = int((days >= TRANSFER_START).sum())
    audit = dict(provider=p["provider"], symbol=p["symbol"], input_sha256=SHA256,
                 clock="UTC+3 proxy for broker calendar labels", warmup=date_label(WARMUP),
                 start=date_label(TRANSFER_START), end_exclusive=date_label(TRANSFER_END),
                 captured_minutes=len(minutes), outside_interval=int((~inside).sum()),
                 closed_minutes_removed=int((inside & ~active).sum()), warmup_minutes=len(m1) - len(bars["M1"]),
                 weekdays=count, entry_minutes=count * 600, bars={tf: len(a) for tf, a in bars.items()},
                 assumed_spread_usd=TRANSFER_SPREAD, quote_basis=p["price_side"],
                 holiday_schedule_verified=False, observed_volume=False)
    return bars, audit


if __name__ == "__main__":
    from m1_setups import candidate_indices

    frames, report = load_transfer()
    indices, *ends = candidate_indices(frames)
    decisions = frames["M1"]["time"][indices]
    require(len(indices) == report["entry_minutes"], "Missing confirmation minutes")
    for frame, end in zip(("H1", "H4", "D1"), ends):
        closes = frames[frame]["time"] + PERIOD[frame]
        require(np.all(closes[end - 1] <= decisions) and np.all(closes[end] > decisions),
                f"Stale or forming {frame} candle selected")
    print(json.dumps(report, indent=2))
