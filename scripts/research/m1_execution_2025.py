"""Offline 2025 XAUUSD-STDc challenge for three fixed MT5 study rules.

Use --capture once to import the exact local archive. Subsequent runs only
require the private NumPy copy. No SDK, network or tick simulation inputs.
"""
import argparse
import hashlib
import json
import os
import struct
import sys
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, SYMBOL, label
from check_m1_history import DAY, PERIOD, date_label, require
from m1_execution_study import CASES, DOC, ExecutionBook, engine, run, selections, summarize, write
from m1_history_extension import DTYPE, aggregate

SOURCE = "e694724005067bd54b449b2cab79660328a7f96767f4f4a9c12e19defde6fff6"
PAYLOAD = "773a9a5de5cd4678095ade2f6b06f7a1b31ee4ef29cce2ff3efc5ace4d9873b2"
CACHE = DATA.parent / "m1-check-2025" / "minutes.npy"
DEST = DOC / "older"
START, END = label("2025-08-25"), label("2026-01-01")
NAMES = ("Trial07", "Momentum09", "E06")


def clock(t):
    return datetime.fromtimestamp(int(t), timezone.utc).strftime("%Y-%m-%d %H:%M")


def check_payload(m):
    require(m.dtype == DTYPE and m.shape == (157638,) and
            hashlib.sha256(m.tobytes()).hexdigest() == PAYLOAD, "Changed 2025 M1 archive")


def capture():
    if CACHE.exists():
        raise FileExistsError(CACHE)
    root = Path(os.environ["APPDATA"]) / "MetaQuotes/Terminal"
    raw = next(root.glob(f"*/bases/VTMarkets-Live 3/history/{SYMBOL}/2025.hcc")).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SOURCE, "Unrecognized 2025 broker snapshot")
    marker = struct.pack("<H", 129) + SYMBOL.encode("utf-16le") + bytes(2)
    offset, parts, summaries = 15144, [], []
    while offset < len(raw):
        require(raw.startswith(marker, offset), "Unexpected 2025 block")
        size, duplicate, _, n = struct.unpack_from("<IIII", raw, offset + 72)
        require(size == duplicate == n * DTYPE.itemsize and 0 < n <= 1440, "Bad 2025 block size")
        block = np.frombuffer(raw, DTYPE, n + 1, offset=offset + 129)
        t = block["time"]
        require(t[0] % DAY == 0 and t[-1] < t[0] + DAY and np.all(np.diff(t) > 0), "Bad daily block")
        summaries.append(block[:1])
        parts.append(block[1:])
        offset += 129 + DTYPE.itemsize + size
    require(offset == len(raw) and len(parts) == 115, "Incomplete 2025 blocks")
    m = np.sort(np.concatenate(parts), order="time")
    check_payload(m)
    require(np.array_equal(aggregate(m, DAY), np.sort(np.concatenate(summaries), order="time")),
            "Embedded daily summaries disagree")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with CACHE.open("xb") as stream:
        np.save(stream, m, allow_pickle=False)


def history(m):
    check_payload(m)
    t = m["time"]
    require(np.all(np.diff(t) > 0) and np.all(t % 60 == 0) and
            np.all(m["tick_volume"] > 0) and np.all(m["spread"] >= 0), "Invalid M1 fields")
    for key in ("open", "high", "low", "close"):
        p = m[key]
        require(np.all(np.isfinite(p) & (p > 0) & (m["low"] <= p) & (p <= m["high"]) &
                       (abs(100*p - np.rint(100*p)) < 1e-7)), f"Invalid M1 {key}")
    days = np.unique(t // DAY) * DAY
    dates = np.arange(label("2025-07-23"), END, DAY)
    expected = dates[((dates // DAY + 3) % 7 < 5) & (dates != label("2025-12-25"))]
    require(np.array_equal(days, expected), "Unexpected broker sessions")
    gaps = np.flatnonzero((np.diff(t) > 60) & (np.diff(t // DAY) == 0))
    missing = np.concatenate([np.arange(t[i] + 60, t[i+1], 60) for i in gaps])
    damaged = np.unique(missing // DAY) * DAY
    excluded = days[np.searchsorted(days, damaged)[:, None] + np.arange(3)].ravel()
    keep = np.setdiff1d(days[days >= START], excluded)
    required = keep[:, None] + 60 * np.arange(9 * 60 - 201, 20 * 60 + 1)
    require(len(keep) == 80 and np.isin(required, t).all(), "Missing decision or holding minutes")

    # Preserve real higher-timeframe history across excluded dates, including the
    # two post-gap sessions. Only the replay and M1 signal dates are restricted.
    bars = {tf: aggregate(m, PERIOD[tf]) for tf in ("H1", "H4", "D1")}
    for tf in ("H4", "D1"):
        require(np.array_equal(aggregate(bars["H1"], PERIOD[tf]), bars[tf]), f"H1 to {tf} mismatch")
    require(np.array_equal(aggregate(bars["H4"], DAY), bars["D1"]), "H4 to D1 mismatch")
    bars["M1"] = m[np.isin(t // DAY * DAY, keep)]
    study = engine(bars, END)
    f = study.f
    require(len(f.i) == 600 * len(keep), "Unexpected signal window")
    plans, hot = selections(study)
    # H1 uses up to 50 closes and the last six highs/lows. D1 uses only
    # the previous session's extremes. Neither may touch an incomplete bar.
    h1 = bars["H1"]["time"][np.unique(f.j[:, None] - np.arange(1, 51))]
    require(not np.isin(h1, missing // 3600 * 3600).any(), "Damaged H1 lookback")
    require(not np.isin(days[f.d - 1], damaged).any(), "Damaged D1 obstacle")

    # H4 uses only 25 closes. The Nov 28 outage straddles noon. Bound the
    # uncertain 08:00 candle's close by the broker's recorded daily range.
    four = bars["H4"]
    expected_h4 = (days[:, None] + np.arange(6) * PERIOD["H4"]).ravel()
    require(np.array_equal(four["time"], expected_h4), "Missing H4 interval")
    affected = np.flatnonzero(np.isin(four["time"] + PERIOD["H4"] - 60, missing))
    require(len(affected) == 1, "Unexpected H4 gaps")
    index = int(affected[0])
    day = int(four["time"][index] // DAY * DAY)
    bounds = bars["D1"][np.searchsorted(days, day)]
    for key in ("low", "high"):
        changed = four.copy()
        changed["close"][index] = bounds[key]
        variant = engine(dict(bars, H4=changed), END)
        alternate, other_hot = selections(variant)
        require(np.array_equal(f.trend, variant.f.trend) and np.array_equal(f.four, variant.f.four)
                and all(plans[k] == alternate[k] for k in NAMES) and hot == other_hot,
                "H4 close uncertainty changes decisions")
    zero = t[m["spread"] == 0]
    audit = dict(symbol=SYMBOL, source="Local 2025.hcc MT5 bid candles, broker calendar labels",
                 source_sha256=SOURCE, m1_payload_sha256=PAYLOAD,
                 archive_start=clock(t[0]), archive_last=clock(t[-1]), minutes=len(t),
                 embedded_daily_summaries_matched_at_import=len(days),
                 start=date_label(START), end_exclusive=date_label(END),
                 warmup_sessions=int(sum(days < START)), sessions_before_exclusions=int(sum(days >= START)),
                 absent_weekdays=["2025-12-25"], gaps=[dict(first=clock(t[i]+60), last=clock(t[i+1]-60),
                     missing_minutes=int((t[i+1]-t[i])//60 - 1)) for i in gaps],
                 exclusion_rule="Each day with an intraday gap and its next two broker sessions",
                 excluded=list(map(date_label, excluded)), sessions=len(keep), decisions=len(f.i),
                 higher_timeframes="M1 to H4 and D1 match H1 aggregation. H4 also matches D1. "
                 "No incomplete H1 or D1 bars in the relevant lookbacks.",
                 uncertain_h4_open=clock(four["time"][index]),
                 affected_decisions=int(sum((f.k > index) & (f.k <= index+25))),
                 h4_close_bounds=[float(bounds[k]) for k in ("low", "high")],
                 sensitivity="Trend and all selected plans unchanged at both recorded daily bounds",
                 zero_spread_fields=len(zero), zero_spread_days=list(map(date_label, np.unique(zero//DAY)*DAY)),
                 assumptions=dict(initial_usd=1000, leverage=500, risk_pct_per_trade=.5,
                                  base_spread=.22, wide_spread=.32, base_slippage_per_fill=.10,
                                  base_round_trip_fee_per_lot=.07,
                                  stress="Double slippage and fees with base spread"),
                 caveats=["No 2025 bid/ask ticks or independent higher timeframe export.",
                          "Fixed spread and assumed fees and slippage. Minute candles cannot show intrabar sequencing.",
                          "Equity drawdown is a modeled intrabar estimate. Gaps can exceed the planned stop budget.",
                          "The H4 test assumes the embedded daily range bounds the missing close.",
                          "Retrospective history check only. Exclusions use whole-session data quality."])
    return study, plans, hot, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Import the pinned local cache once")
    if parser.parse_args().capture:
        capture()
    study, plans, hot, audit = history(np.load(CACHE, allow_pickle=False))
    factory = partial(ExecutionBook, hot=hot)
    rows = []
    for name in NAMES:
        case = next(c for c in CASES if c.name == name)
        for phase, opts in (("base", {}), ("wide", dict(spread=.32)), ("stress", dict(cost=2))):
            r, book = run(case, study.f.m, plans[name], START, END, book_type=factory, **opts)
            require(r["days"] == audit["sessions"], "Replay calendar mismatch")
            cost = opts.get("cost", 1)
            require(book.fee == .07*cost and book.slip == .10*cost and r["spread"] == opts.get("spread", .22),
                    "Cost model changed")
            rows.append(summarize(case, phase, None, r, book))
            print(name, phase, r["closed"], r["net_usd"], r["equity_drawdown_pct"])
    DEST.mkdir(parents=True, exist_ok=True)
    write("results.csv", rows, DEST)
    (DEST / "coverage.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
