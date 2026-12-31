"""Offline checks for joining verified observations into one account replay."""
import csv
import io
import sys
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_dispatch
import m1_execution_data
import m1_forward as forward
import test_m1_demo_observe as fixture
from test_m1_demo_observe import DAY, START, TERMINAL, fake_terminal, observe


class ForwardCapture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        output = patch.object(observe, "OUTPUT", Path(temp.name) / "observations")
        output.start()
        self.addCleanup(output.stop)
        self.mt = fake_terminal()

    def capture(self, *dates):
        return observe.collect(self.mt, TERMINAL, list(dates))

    def assert_same(self, actual, reference):
        bars, tape, coverage, start, end = actual
        other, quotes, report, first, last = reference
        self.assertEqual((coverage, start, end), (report, first, last))
        self.assertEqual(set(bars), set(other))
        for frame in bars:
            np.testing.assert_array_equal(bars[frame], other[frame])
        np.testing.assert_array_equal(tape, quotes)

    def test_combined_or_split_in_either_order_matches_original_archive(self):
        together = self.capture(START, START+DAY)
        first, second = self.capture(START), self.capture(START+DAY)
        reference = m1_execution_data.demo(together)
        for folders in ([together], [first, second], [second, first]):
            with self.subTest(count=len(folders), first=folders[0].name):
                self.assert_same(forward.load_captures(folders), reference)

    def test_ordinary_weekend_is_allowed_but_skipped_broker_day_is_not(self):
        # The fixture's first Tuesday follows a Friday and Monday of quotes.
        friday, monday = START-4*DAY, START-DAY
        a, b = self.capture(friday), self.capture(monday)
        self.assert_same(forward.load_captures([b, a]),
                         m1_execution_data.demo(self.capture(friday, monday)))
        for earlier, later in ((a, self.capture(START)), (b, self.capture(START+DAY))):
            with self.assertRaisesRegex(ValueError, "Missing broker session"):
                forward.load_captures([later, earlier])

    def test_empty_duplicate_and_partially_overlapping_archives_rejected(self):
        day = self.capture(START)
        for folders in ([], [day, day], [day, self.capture(START)],
                        [self.capture(START+DAY), self.capture(START, START+DAY)]):
            with self.assertRaises(ValueError):
                forward.load_captures(folders)

    def test_revised_warmup_prices_fail_even_when_individual_captures_verify(self):
        first = self.capture(START)
        rates = self.mt.copy_rates_range.side_effect
        for revised in (START-DAY, START):
            def changed(symbol, frame, start, end):
                data = rates(symbol, frame, start, end)
                # Alter the same high in the warmup and its D1 aggregate.
                if frame in ("D1", "M1"):
                    data["high"][data["time"]//DAY == revised//DAY] += .01
                return data

            self.mt.copy_rates_range.side_effect = changed
            second = self.capture(START+DAY)
            observe.verify_capture(second)
            with self.assertRaisesRegex(ValueError, "Inconsistent overlapping warmup"):
                forward.load_captures([first, second])

    def test_development_cutoff_includes_december_26(self):
        # Shift the fake Tuesday to each boundary date, including a synthetic
        # Saturday. The date gate must reject it before session-hour checks.
        for day in ("2026-12-25", "2026-12-26"):
            start = observe.label(day)
            shift = start-START
            self.mt = fake_terminal()
            rates = self.mt.copy_rates_range.side_effect
            quotes = self.mt.copy_ticks_range.side_effect
            latest = self.mt.copy_rates_from_pos().copy()
            latest["time"] += shift

            def shifted_rates(symbol, frame, a, z):
                rows = rates(symbol, frame, a-shift, z-shift)
                rows["time"] += shift
                return rows

            def shifted_quotes(symbol, a, z, flags):
                rows = quotes(symbol, a-shift, z-shift, flags)
                rows["time_msc"] += shift*1000
                return rows

            self.mt.copy_rates_from_pos = lambda *args: latest
            self.mt.copy_rates_range.side_effect = shifted_rates
            self.mt.copy_ticks_range.side_effect = shifted_quotes
            folder = self.capture(start)
            with self.assertRaisesRegex(ValueError, "development period"):
                forward.load_captures([folder])

    def test_quiet_session_retained_in_every_frozen_case(self):
        data = forward.load_captures([self.capture(START)])
        rows, trades, requests = m1_dispatch.compare_demo(*data)
        self.assertEqual(len(rows), 16)
        self.assertEqual((trades, requests), ([], []))
        for row in rows:
            self.assertEqual((row["days"], row["signals"], row["closed"]), (1, 0, 0))
            self.assertEqual((row["net_usd"], row["balance"]), (0., 1000.))

    def test_automatic_scan_needs_a_complete_capture_and_retains_inactive_days(self):
        with redirect_stdout(io.StringIO()):
            self.assertIsNone(forward.check_saved())
            (observe.OUTPUT/"interrupted").mkdir(parents=True)
            self.assertIsNone(forward.check_saved())
            self.capture(START+DAY)
            self.capture(START)
            dest = forward.check_saved()
            self.assertNotEqual(forward.check_saved(),dest)
        with (dest/"summary.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),4)
        self.assertTrue(all(int(t["flat"])==2 and float(t["balance"])==1000 for t in rows))
        self.assertFalse((dest/"trades.csv").exists())


if __name__ == "__main__":
    unittest.main()
