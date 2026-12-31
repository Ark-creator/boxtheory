"""Synthetic terminal and market data only. No MT5 import or connection."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_demo_observe as observe
from m1_history_extension import DTYPE, aggregate

DAY = observe.DAY
START = observe.label("2027-01-05")
TERMINAL = Path("mock-terminal/terminal64.exe")


def fake_terminal():
    dates = np.arange(START - observe.WARMUP, START + 3 * DAY, DAY)
    weekdays = dates[(dates // DAY + 3) % 7 < 5]
    times = (weekdays[:, None] + np.arange(60, 1438) * 60).ravel()
    minutes = np.zeros(len(times), dtype=DTYPE)
    minutes["time"], minutes["tick_volume"], minutes["spread"] = times, 1, 20
    for field in ("open", "high", "low", "close"):
        minutes[field] = 3123.
    candles = {tf: aggregate(minutes, step) for tf, step in observe.PERIOD.items()}

    def rates(symbol, frame, start, end):
        bars = candles[frame]
        return bars[(bars["time"] >= start) & (bars["time"] <= end)]

    def quotes(symbol, start, end, flags):
        t = times[(times >= start) & (times < end)]
        rows = np.empty(len(t) * 2 + 1, dtype=observe.TICK_TYPE)
        rows["time_msc"] = np.r_[np.repeat(t * 1000, 2) + np.tile([0, 250], len(t)), end * 1000]
        rows["bid"], rows["ask"] = 3123., 3123.20
        rows["ask"][1::2] += .01  # Ask-only updates belong on the tape.
        return rows

    return SimpleNamespace(
        ACCOUNT_TRADE_MODE_DEMO=0, COPY_TICKS_ALL=-1,
        terminal_info=lambda: SimpleNamespace(connected=True, path=TERMINAL.parent),
        account_info=Mock(return_value=SimpleNamespace(trade_mode=0, login=17, server="demo")),
        symbol_info=lambda symbol: SimpleNamespace(visible=True, **observe.SPEC),
        copy_rates_from_pos=lambda *args: candles["D1"][-1:],
        copy_rates_range=Mock(side_effect=rates), copy_ticks_range=Mock(side_effect=quotes),
        **{"TIMEFRAME_" + tf: tf for tf in observe.PERIOD})


class DemoCaptureTests(unittest.TestCase):
    def setUp(self):
        self.mt = fake_terminal()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        output = patch.object(observe, "OUTPUT", Path(tmp.name) / "observe")
        output.start()
        self.addCleanup(output.stop)

    def test_archive_round_trip_and_changed_hash(self):
        days = [START, START + DAY]
        folder = observe.collect(self.mt, TERMINAL, days)
        self.assertNotEqual(folder, observe.collect(self.mt, TERMINAL, days))
        warmup, data = observe.verify_capture(folder)
        self.assertEqual(len(warmup), 25 * 1378)
        self.assertEqual(list(data), ["2027-01-05", "2027-01-06"])
        self.assertEqual(len(data["2027-01-05"]["ticks"]), 2 * 1378)
        with (folder / "warmup.npy").open("ab") as stream:
            stream.write(b"changed")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            observe.verify_capture(folder)

    def test_non_demo_unknown_and_incomplete_session_refused(self):
        for mode in (1, 2, None, False):
            self.mt.account_info.return_value.trade_mode = mode
            with self.assertRaisesRegex(ValueError, "demo"):
                observe.collect(self.mt, TERMINAL, [START])
        self.mt.account_info.return_value.trade_mode = 0
        with self.assertRaisesRegex(ValueError, "next broker"):
            observe.collect(self.mt, TERMINAL, [START + 2 * DAY])
        self.mt.copy_rates_range.assert_not_called()
        self.mt.copy_ticks_range.assert_not_called()
        self.assertFalse(observe.OUTPUT.exists())

    def test_wrong_terminal_or_contract_refused(self):
        with self.assertRaisesRegex(ValueError, "requested path"):
            observe.collect(self.mt, Path("different/terminal64.exe"), [START])
        self.mt.symbol_info = lambda symbol: SimpleNamespace(visible=False)
        with self.assertRaisesRegex(ValueError, "study symbol"):
            observe.collect(self.mt, TERMINAL, [START])
        self.mt.copy_rates_range.assert_not_called()
        self.assertFalse(observe.OUTPUT.exists())

    def test_failed_sessions_never_have_a_replay_manifest(self):
        original = self.mt.copy_ticks_range.side_effect

        def corrupt(*args):
            ticks = original(*args)
            ticks["bid"][1] -= .01
            return ticks

        self.mt.copy_ticks_range.side_effect = corrupt
        with self.assertRaisesRegex(ValueError, "Ticks to M1"):
            observe.collect(self.mt, TERMINAL, [START])
        self.mt.copy_ticks_range.side_effect = original
        demo = self.mt.account_info.return_value
        self.mt.account_info.side_effect = [demo, demo, demo, SimpleNamespace(trade_mode=2)]
        with self.assertRaisesRegex(ValueError, "demo"):
            observe.collect(self.mt, TERMINAL, [START])
        self.assertFalse(list(observe.OUTPUT.rglob("manifest.json")))


if __name__ == "__main__":
    unittest.main()
