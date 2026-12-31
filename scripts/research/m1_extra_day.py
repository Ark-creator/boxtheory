"""One additional closed broker day for the M1 study. Offline unless --capture is given."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, END, SYMBOL
from check_m1_history import DAY, PERIOD, date_label, load_inputs, reconcile, require

TERMINAL = Path(r"C:\Program Files\MetaTrader 5\terminal64.exe")
CACHE = DATA.parent / "m1-refine-2026-12-17" / (date_label(END) + ".npz")


def verify(rows):
    for frame, seconds in PERIOD.items():
        data = rows[frame]
        t = data["time"]
        require(t.dtype.kind == "i" and len(t) and t[0] >= END and t[-1] < END + DAY
                and np.all(t % seconds == 0) and np.all(np.diff(t) > 0), f"{frame} clock")
        for key in ("open", "high", "low", "close"):
            x = data[key]
            require(np.all(np.isfinite(x) & (x > 0) & (x >= data["low"]) & (x <= data["high"])),
                    f"{frame} {key} invalid")
        require(np.all(data["tick_volume"] > 0), f"{frame} empty bar")
    m = rows["M1"]
    # Same full weekday as the preceding day, including warmup and the exit buffer.
    expected = END + 60 * np.arange(60, 23 * 60 + 58)
    require(np.array_equal(m["time"], expected), "Expected continuous M1 from 01:00 through 23:57")
    return {tf: reconcile("M1 to " + tf, rows[tf], m["time"], PERIOD[tf], m)
            for tf in ("H1", "H4", "D1")}


def capture():
    if CACHE.exists():
        raise FileExistsError(CACHE)
    import MetaTrader5 as mt

    # The SDK can launch a terminal if absent. Require the intended running process.
    paths = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "Get-Process -Name terminal64 -ErrorAction Stop | Select-Object -ExpandProperty Path"],
        creationflags=subprocess.CREATE_NO_WINDOW, text=True)
    require(TERMINAL in map(Path, paths.splitlines()), "Study terminal must already be running")
    if not mt.initialize(str(TERMINAL), timeout=10000):
        raise RuntimeError("Could not attach to the running terminal")
    try:
        terminal, s = mt.terminal_info(), mt.symbol_info(SYMBOL)
        require(terminal and terminal.connected and Path(terminal.path) == TERMINAL.parent
                and s and s.visible, "Expected terminal and visible study symbol required")
        require((s.currency_base, s.currency_profit, s.chart_mode, s.trade_tick_size, s.point,
                 s.trade_stops_level, s.trade_contract_size, s.volume_min, s.volume_step, s.volume_max)
                == ("XAU", "USD", 0, .01, .01, 20, 1., .01, .01, 1000.), "Symbol specification changed")
        rows = {}
        for frame in PERIOD:
            part = mt.copy_rates_range(SYMBOL, getattr(mt, "TIMEFRAME_" + frame), END, END + DAY - 1)
            require(part is not None and len(part), f"No {frame} bars")
            rows[frame] = part
    finally:
        mt.shutdown()
    verify(rows)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with CACHE.open("xb") as stream:
        np.savez(stream, **rows)


def append_day(bars):
    """Attach the archived day to the previously verified broker history, leaving inputs intact."""
    with np.load(CACHE, allow_pickle=False) as archive:
        rows = {frame: archive[frame] for frame in PERIOD}
    matches = verify(rows)
    combined = {}
    for frame, extra in rows.items():
        base = bars[frame]
        require(base.dtype == extra.dtype and END - DAY <= base["time"][-1] < END,
                f"{frame} incompatible base history")
        combined[frame] = np.concatenate((base, extra))
    audit = dict(symbol=SYMBOL, date=date_label(END), input_sha256=hashlib.sha256(CACHE.read_bytes()).hexdigest(),
                 bar_counts={key: len(values) for key, values in rows.items()},
                 matched_ohlc_and_tick_volume_from_m1=matches, entry_minutes=600, intraday_missing_minutes=0)
    return combined, audit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Read the extra day from the running MT5 terminal once")
    if parser.parse_args().capture:
        capture()
    print(json.dumps(append_day(load_inputs()[0])[1], indent=2))
