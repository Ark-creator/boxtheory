"""One-off historical market data capture for the GoldLogic M1 study."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "storage/app/private/signal-research/m1-swing-2026-12-16"
SYMBOL = "XAUUSD-STDc"


def label(day):
    """Encode broker calendar labels with no computer-local time conversion."""
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())


START = label("2026-09-07")
END = label("2026-12-16")


def capture(mt):
    terminal, symbol = mt.terminal_info(), mt.symbol_info(SYMBOL)
    if not terminal or not terminal.connected or not symbol or not symbol.visible:
        raise RuntimeError("Connected terminal with the study symbol already visible required")
    if (symbol.currency_base, symbol.currency_profit, symbol.chart_mode, symbol.trade_tick_size,
            symbol.point, symbol.trade_stops_level) != ("XAU", "USD", 0, .01, .01, 20):
        raise ValueError("Symbol specifications do not match the study")
    DATA.mkdir(parents=True, exist_ok=True)
    for frame in ["M1", "H1", "H4", "D1"]:
        path = DATA / (frame + ".npy")
        if path.exists():
            continue
        start = START if frame == "M1" else label("2026-08-24")
        chunks = []
        step = 28 * 86400
        for t in range(start, END, step):
            chunk = mt.copy_rates_range(SYMBOL, getattr(mt, "TIMEFRAME_" + frame), t, min(t + step, END) - 1)
            if chunk is None or not len(chunk):
                raise RuntimeError(f"Missing {frame} chunk, SDK code {mt.last_error()[0]}")
            chunks.append(chunk)
        bars = np.concatenate(chunks)
        if bars[0]["time"] >= start + 86400 or bars[-1]["time"] < END - 86400:
            raise RuntimeError(f"Incomplete {frame} capture, SDK code {mt.last_error()[0]}")
        print(frame, len(bars))
        with path.open("xb") as file:
            np.save(file, bars, allow_pickle=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", type=Path, required=True, help="Already running MT5 executable")
    args = parser.parse_args()
    import MetaTrader5 as mt

    if not mt.initialize(str(args.terminal), timeout=15000):
        raise SystemExit("Could not connect to the specified terminal")
    try:
        capture(mt)
    finally:
        mt.shutdown()
