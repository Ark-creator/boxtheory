"""Collect closed MT5 demo sessions for offline replay. No orders or account changes.

Use broker dates, e.g. --terminal "C:\\Program Files\\MetaTrader 5\\terminal64.exe"
--day 2027-01-05 --day 2027-01-06. A later D1 candle must already exist.
Use --verify DIRECTORY to recheck saved data without loading the MT5 SDK.
"""
import argparse
import ctypes
import hashlib
import json
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA, SYMBOL, label
from check_m1_history import DAY, PERIOD, date_label, reconcile, require

OUTPUT = DATA.parent / "m1-demo-observe"
WARMUP = 35 * DAY
TICK_TYPE = np.dtype([("time_msc", "<i8"), ("bid", "<f8"), ("ask", "<f8")])
SPEC = dict(name=SYMBOL, currency_base="XAU", currency_profit="USD", chart_mode=0,
            trade_tick_size=.01, point=.01, trade_stops_level=20, trade_contract_size=1.,
            volume_min=.01, volume_step=.01, volume_max=1000.)


def check_running(terminal):
    require(sys.platform == "win32" and terminal.is_absolute() and
            terminal.name.lower() == "terminal64.exe" and terminal.is_file(),
            "Specify the absolute path to the running Windows terminal64.exe")
    paths = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
         "$paths = Get-Process -Name terminal64 -ErrorAction SilentlyContinue | "
         "Select-Object -ExpandProperty Path; Write-Output $paths"],
        creationflags=subprocess.CREATE_NO_WINDOW, encoding="utf-8-sig", timeout=15)
    require(terminal in map(Path, paths.splitlines()), "The specified terminal must already be running")


def block_child_processes():
    """Prevent the SDK launching MT5 even if it exits after the process check.

    The Windows mitigation applies only to this short-lived collector process.
    """
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.SetProcessMitigationPolicy.argtypes = [wintypes.DWORD, wintypes.LPVOID, ctypes.c_size_t]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetProcessMitigationPolicy.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID,
                                                   ctypes.c_size_t]
    policy = 13  # ProcessChildProcessPolicy
    flags = wintypes.DWORD(1)  # NoChildProcessCreation
    size = ctypes.sizeof(flags)
    require(kernel.SetProcessMitigationPolicy(policy, ctypes.byref(flags), size),
            "Windows could not block child processes")
    flags.value = 0
    require(kernel.GetProcessMitigationPolicy(kernel.GetCurrentProcess(), policy, ctypes.byref(flags),
                                               size) and flags.value == 1,
            "Child process protection could not be confirmed")


def demo_identity(mt, terminal):
    info = mt.terminal_info()
    require(info and info.connected and Path(info.path) == terminal.parent,
            "Expected a connected terminal at the requested path")
    account = mt.account_info()
    mode = getattr(account, "trade_mode", None)
    require(type(mode) is int and mode == mt.ACCOUNT_TRADE_MODE_DEMO and
            account.login and account.server, "A confirmed demo account is required")
    symbol = mt.symbol_info(SYMBOL)
    require(symbol and symbol.visible and all(getattr(symbol, k, None) == v for k, v in SPEC.items()),
            f"Expected the visible study symbol {SYMBOL} with unchanged contract settings")
    # Only compare in memory. Never put the account identifier in output or logs.
    return account.login, account.server


def check_bars(frame, rows, start, end):
    require(rows is not None and len(rows), f"Missing {frame} rates")
    t = rows["time"]
    require(t.dtype.kind == "i" and start <= t[0] and t[-1] < end and
            np.all(t % PERIOD[frame] == 0) and np.all(np.diff(t) > 0), f"Invalid {frame} clock")
    for key in ("open", "high", "low", "close"):
        p = rows[key]
        require(np.all(np.isfinite(p) & (p > 0) & (p >= rows["low"]) & (p <= rows["high"])),
                f"Invalid {frame} {key}")
    require(np.all(rows["tick_volume"] > 0), f"Empty {frame} bar")


def check_history(warmup, daily, starts, latest):
    first, last = starts[0], starts[-1]
    require(last < latest and latest % DAY == 0, "Wait for the next broker D1 candle before capture")
    check_bars("D1", daily, first - WARMUP, last + DAY)
    check_bars("M1", warmup, first - WARMUP, first)
    t = daily["time"]
    require(np.array_equal(t[t >= first], starts), "Include every broker session in the requested range")
    require(t[0] < first - WARMUP + 5 * DAY and np.all(np.diff(t) <= 4 * DAY),
            "Incomplete daily history")
    reconcile("Warmup M1 to D1", daily[t < first], warmup["time"], DAY, warmup)


def check_day(rows, start, daily):
    for frame in PERIOD:
        check_bars(frame, rows[frame], start, start + DAY)
    require(np.array_equal(rows["D1"], daily[daily["time"] == start]), "Daily candle changed")
    m = rows["M1"]
    t = m["time"]
    require(t[0] <= start + (9 * 60 - 201) * 60 and t[-1] >= start + (19 * 60 + 30) * 60 and
            np.all(np.diff(t) == 60), "Missing minutes or insufficient session coverage")
    for frame in ("H1", "H4", "D1"):
        reconcile("M1 to " + frame, rows[frame], t, PERIOD[frame], m)
    ticks = rows["ticks"]
    require(ticks.dtype == TICK_TYPE and len(ticks), "Missing or invalid bid/ask data")
    ms, bid, ask = (ticks[k] for k in TICK_TYPE.names)
    require(start * 1000 <= ms[0] and ms[-1] < (start + DAY) * 1000 and np.all(np.diff(ms) > 0),
            "Wrong tick day, duplicate or out-of-order timestamp")
    require(np.all(np.isfinite(bid) & np.isfinite(ask) & (bid > 0) & (ask >= bid)), "Invalid quote")
    reconcile("Ticks to M1", m, ms // 1000, 60, None, bid)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def collect(mt, terminal, starts):
    identity = demo_identity(mt, terminal)
    current = mt.copy_rates_from_pos(SYMBOL, mt.TIMEFRAME_D1, 0, 1)
    require(current is not None and len(current) == 1, "No current broker D1 candle")
    latest = int(current["time"][0])
    require(starts[-1] < latest, "Wait for the next broker D1 candle before capture")
    first = starts[0]
    daily = mt.copy_rates_range(SYMBOL, mt.TIMEFRAME_D1, first - WARMUP, starts[-1] + DAY - 1)
    warmup = mt.copy_rates_range(SYMBOL, mt.TIMEFRAME_M1, first - WARMUP, first - 1)
    check_history(warmup, daily, starts, latest)
    require(demo_identity(mt, terminal) == identity, "Demo session changed")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=date_label(first) + "-", dir=OUTPUT))
    hashes = {}
    for filename, array in (("warmup.npy", warmup), ("daily.npy", daily)):
        with (folder / filename).open("xb") as stream:
            np.save(stream, array, allow_pickle=False)
        hashes[filename] = digest(folder / filename)
    for start in starts:
        require(demo_identity(mt, terminal) == identity, "Demo session changed")
        rows = {frame: mt.copy_rates_range(SYMBOL, getattr(mt, "TIMEFRAME_" + frame),
                                           start, start + DAY - 1) for frame in PERIOD}
        raw = mt.copy_ticks_range(SYMBOL, start, start + DAY, mt.COPY_TICKS_ALL)
        require(demo_identity(mt, terminal) == identity, "Demo session changed")
        require(raw is not None and len(raw), f"No ticks for {date_label(start)}")
        # MT5 may include the first quote of the next day at the upper boundary.
        raw = raw[raw["time_msc"] < (start + DAY) * 1000]
        ticks = np.empty(len(raw), dtype=TICK_TYPE)
        for key in TICK_TYPE.names:
            ticks[key] = raw[key]
        rows["ticks"] = ticks
        check_day(rows, start, daily)
        filename = date_label(start) + ".npz"
        with (folder / filename).open("xb") as stream:
            np.savez(stream, allow_pickle=False, **rows)
        hashes[filename] = digest(folder / filename)
    # An interrupted or failed collection has no valid manifest and cannot be replayed.
    manifest = dict(version=1, demo=True, symbol=SPEC, captured_utc=datetime.now(timezone.utc).isoformat(),
                    clock="Broker calendar labels, no UTC shift", latest_d1=date_label(latest),
                    days=list(map(date_label, starts)), sha256=hashes)
    with (folder / "manifest.json").open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
    return folder


def verify_capture(directory):
    """Recheck the stored hashes, quotes and candles without connecting to a terminal."""
    folder = Path(directory)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    require(manifest["version"] == 1 and manifest["demo"] is True and manifest["symbol"] == SPEC,
            "Unexpected capture format or contract")
    starts = [label(day) for day in manifest["days"]]
    require(starts and starts == sorted(set(starts)) and
            list(map(date_label, starts)) == manifest["days"], "Invalid session dates")

    def checked(name):
        path = folder / name
        require(digest(path) == manifest["sha256"][name], f"Checksum mismatch for {name}")
        return np.load(path, allow_pickle=False)

    warmup, daily = checked("warmup.npy"), checked("daily.npy")
    check_history(warmup, daily, starts, label(manifest["latest_d1"]))
    days = {}
    for start in starts:
        day = date_label(start)
        with checked(day + ".npz") as stored:
            rows = {key: stored[key] for key in (*PERIOD, "ticks")}
        check_day(rows, start, daily)
        days[day] = rows
    return warmup, days


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--terminal", type=Path, help="Already running terminal64.exe on a demo account")
    mode.add_argument("--verify", type=Path, help="Check an existing observation directory offline")
    parser.add_argument("--day", action="append", type=date.fromisoformat,
                        help="Closed broker date YYYY-MM-DD. Repeat for consecutive sessions")
    args = parser.parse_args()
    if args.verify:
        if args.day:
            parser.error("--day applies only to capture")
        warmup, days = verify_capture(args.verify)
        counts = {k: len(v["ticks"]) for k, v in days.items()}
        print(json.dumps(dict(warmup_minutes=len(warmup), ticks=counts)))
        return
    if not args.day or len(set(args.day)) != len(args.day):
        parser.error("Supply one --day per distinct closed broker session")
    starts = sorted(label(day.isoformat()) for day in args.day)
    check_running(args.terminal)
    block_child_processes()
    import MetaTrader5 as mt
    if not mt.initialize(str(args.terminal), timeout=10000):
        raise RuntimeError("Could not attach to the specified running terminal")
    try:
        print(collect(mt, args.terminal, starts))
    finally:
        mt.shutdown()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from None
