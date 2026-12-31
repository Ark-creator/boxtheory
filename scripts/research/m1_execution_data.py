"""Offline validation for the December 26 MT5 historical quote extension."""
from hashlib import sha256
import numpy as np

from capture_m1_swing import ROOT, SYMBOL, label
from check_m1_history import DAY, END, TICK_START, PERIOD, date_label, reconcile, load_inputs, require
from m1_history_extension import CACHE, EXT_START, EXT_END, M1_SHA256, aggregate

PRIVATE = ROOT / "storage/app/private/signal-research/m1-execution-2026-12-26"
DOC = ROOT / "docs/research/m1-execution-mt5-2026-12-26"
FINAL = label("2026-12-25")
OLD_DIGEST = "361b4ae94c8109a43cd9bf4ecde8fcb1e487be3a5be21622bdd000f84c1ee512"
DIGEST = "79b695cb3a9407aab01b5e081aba015da5d6a3249392e190cccff6a39fa5aeae"


def frames(m, start):
    out = {tf: aggregate(m, seconds) for tf, seconds in PERIOD.items() if tf != "M1"}
    out["M1"] = m[m["time"] >= start]
    return out


def coverage(m, tape, start, end):
    minutes = m[(m["time"] >= start) & (m["time"] < end)]
    times = minutes["time"]
    days = np.unique(times // DAY) * DAY
    mandatory = days[:, None] + 60*np.arange(9*60-201, 19*60+31)
    require(np.isin(mandatory, times).all(), "Missing study minutes")
    ms, bid, ask = (tape[k] for k in ("time_msc", "bid", "ask"))
    require(len(ms) and np.all(np.diff(ms) > 0) and np.all(np.isfinite(ask) &
            np.isfinite(bid) & (bid > 0) & (ask >= bid)), "Invalid historical quote")
    reconcile("bid tape", minutes, ms//1000, 60, None, bid)
    rows = []
    for d in days:
        i, j = np.searchsorted(ms, [d*1000, (d+DAY)*1000])
        rows.append(dict(date=date_label(d), minutes=int((times//DAY == d//DAY).sum()),
                         quotes=int(j-i), max_gap_ms=int(np.diff(ms[i:j]).max()),
                         first_ms=int(ms[i]-d*1000), last_ms=int(ms[j-1]-d*1000),
                         median_spread=round(float(np.median(ask[i:j]-bid[i:j])), 4)))
    return rows


def history():
    _, old, audit = load_inputs()
    require(audit["input_sha256"] == OLD_DIGEST, "Original data changed")
    original = np.load(CACHE, allow_pickle=False)
    require(sha256(original.tobytes()).hexdigest() == M1_SHA256, "Original candles changed")
    h = sha256()
    files = {}
    for path in sorted(PRIVATE.glob("*.npy")):
        h.update(path.read_bytes())
        files[path.stem] = np.load(path, allow_pickle=False)
    require(h.hexdigest() == DIGEST, "New SDK archive changed")
    recent = files.pop("M1")
    sample = files.pop(date_label(TICK_START))
    require(np.array_equal(old[:len(sample)], sample), "December 4 quotes changed")
    overlap = recent[recent["time"] < EXT_END]
    require(np.array_equal(overlap, original[original["time"] >= recent["time"][0]]),
            "Overlapping candles changed")
    complete = np.concatenate([original, recent[recent["time"] >= EXT_END]])
    tape = np.concatenate([old, *files.values()])
    rows = coverage(complete, tape, TICK_START, FINAL)
    require(len(rows) == 15 and len(files) == 7, "Tick day count")
    meta = dict(symbol=SYMBOL, previous_sha256=OLD_DIGEST, candle_sha256=M1_SHA256,
                sdk_combined_sha256=DIGEST, new_sdk_m1_count=len(recent),
                matched_sdk_overlap=len(overlap), matched_dec4_quotes=len(sample),
                sessions=len(rows), reconciled_m1=sum(r["minutes"] for r in rows),
                ticks=len(tape), previous_ticks=len(old), new_ticks=len(tape)-len(old),
                first_quote_date=date_label(TICK_START), end_exclusive=date_label(FINAL),
                first_available_after_requests={date:"2026-12-04" for date in (
                    "2026-01-02","2026-06-01","2026-11-30","2026-12-01","2026-12-04")})
    return frames(complete, EXT_START), tape, rows, meta


def demo(directory):
    from m1_demo_observe import verify_capture
    warmup, days = verify_capture(directory)
    start = label(min(days))
    end = label(max(days)) + DAY
    m = np.concatenate([warmup, *(days[k]["M1"] for k in sorted(days))])
    ticks = np.concatenate([days[k]["ticks"] for k in sorted(days)])
    return frames(m, start), ticks, coverage(m, ticks, start, end), start, end
