"""Capture only historical quotes for the December V2 study. No trading calls."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "storage/app/private/signal-research/scalper-mt5-2026-12-16"
SYMBOL = "XAUUSD-STDc"
DAY = 86400


def epoch(date):
    return int(datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp())


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


START, END = epoch("2026-11-03"), epoch("2026-12-16")
# Preserve SDK labels as returned. Include warmup and room for clock sensitivities.
FROM_LABEL, TO_LABEL = START - DAY, END + 3 * 3600


def capture(mt5, ticks):
    info = mt5.terminal_info()
    symbol = mt5.symbol_info(SYMBOL)
    if not info or not info.connected or not symbol or not symbol.visible:
        raise RuntimeError("Expected a connected terminal with the study symbol already visible")
    if (symbol.currency_base, symbol.currency_profit, symbol.chart_mode) != ("XAU", "USD", 0):
        raise ValueError("Expected bid-based USD gold candles")
    spec = dict(symbol=SYMBOL, point=symbol.point, grid=symbol.trade_tick_size,
                minimum_distance=symbol.trade_stops_level * symbol.point)
    if spec["point"] <= 0 or spec["grid"] <= 0 or spec["minimum_distance"] < 0:
        raise ValueError("Invalid symbol metadata")
    DATA.mkdir(parents=True, exist_ok=True)
    metadata = DATA / "spec.json"
    if metadata.exists():
        if json.loads(metadata.read_text()) != spec:
            raise ValueError("Study symbol settings changed")
    else:
        with metadata.open("x") as file:
            json.dump(spec, file)
    print(spec, flush=True)
    for name, frame in [("m5", mt5.TIMEFRAME_M5), ("m1", mt5.TIMEFRAME_M1)]:
        path = DATA / (name + ".npy")
        if path.exists():
            continue
        bars = mt5.copy_rates_range(SYMBOL, frame, FROM_LABEL, TO_LABEL - 1)
        if bars is None or not len(bars):
            raise RuntimeError(f"Missing {name} data, SDK code {mt5.last_error()[0]}")
        print(name, len(bars), iso(bars[0]["time"]), iso(bars[-1]["time"]), flush=True)
        with path.open("xb") as file:
            np.save(file, bars, allow_pickle=False)
    if not ticks:
        return
    # One file per source date. Never overwrite previously captured history.
    for start in reversed(range(START, TO_LABEL, DAY)):
        end = min(start + DAY, TO_LABEL)
        path = DATA / (iso(start)[:10] + ".npy")
        if path.exists():
            continue
        rows = mt5.copy_ticks_range(SYMBOL, start, end, mt5.COPY_TICKS_ALL)
        if rows is None:
            raise RuntimeError(f"Tick request failed at {start}, SDK code {mt5.last_error()[0]}")
        rows = rows[(rows["time"] >= start) & (rows["time"] < end)]
        quotes = np.empty(len(rows), dtype=[("time_msc", "i8"), ("bid", "f8"), ("ask", "f8")])
        for key in quotes.dtype.names:
            quotes[key] = rows[key]
        with path.open("xb") as file:
            np.save(file, quotes, allow_pickle=False)
        print(path.stem, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", required=True, type=Path, help="Path to the already running terminal")
    parser.add_argument("--ticks", action="store_true", help="Also request bid/ask tick history")
    args = parser.parse_args()
    import MetaTrader5 as mt5

    if not mt5.initialize(str(args.terminal), timeout=15000):
        raise SystemExit(f"Terminal unavailable, SDK code {mt5.last_error()[0]}")
    try:
        capture(mt5, args.ticks)
    finally:
        mt5.shutdown()
