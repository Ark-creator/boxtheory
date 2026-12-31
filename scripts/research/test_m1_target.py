"""Target caps, entry filters and spread assumptions for one-minute gold."""
import sys
import unittest
from pathlib import Path
from dataclasses import replace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_target import CASES, TargetBook, Trial, lagged_proxy, quote_guard
from m1_calendar import calendar_windows
from test_m1_managed import BUY, SELL, OPEN


class TargetTests(unittest.TestCase):
    def test_ten_trial_files_match_the_simulator(self):
        root = Path(__file__).resolve().parents[2]/"mt5/GoldLogic_M1_Evidence"
        self.assertEqual(len(CASES), 12)
        for case in CASES[2:]:
            preset = root/f"Round19-Trial{case.name}.set"
            p = dict(line.split("=") for line in preset.read_text().splitlines())
            self.assertEqual((int(p["InpEntryFilter"]), int(p["InpMinutes"]), float(p["InpTargetR"])),
                             (case.mask, case.minutes, case.cap))
            self.assertEqual((p["InpPolicy"], p["InpRiskPercent"], p["InpMaxTickets"]), ("2", "0.50", "10"))

    def test_cost_and_room_checks_both_sides(self):
        for side in [1, -1]:
            bracket = (100., 100.-side*3.73, 100.+side*8.27)
            self.assertIsNone(quote_guard(24, side, 100., 100.21, bracket))
            self.assertEqual(quote_guard(8, side, 100., 100.22, bracket), "high_cost")
            closer = (100., bracket[1], bracket[2]-.01*side)
            self.assertEqual(quote_guard(16, side, 100., 100.21, closer), "net_room")

    def test_no_filter_override_of_shortened_target(self):
        obstacle = replace(BUY, obstacle=105.)
        for mask, accepted in [(0, True), (16, False)]:
            book = TargetBook(Trial("x", mask, 60, 4))
            book.step(OPEN, 100., 100.22, obstacle, 100., low=100., high=100.)
            self.assertEqual(bool(book.active), accepted)
            if accepted:
                self.assertAlmostEqual(book.active[0].target, 104.90)

    def test_sixty_minutes_and_end_of_day(self):
        for hour, elapsed in [(9, 60), (18, 35)]:
            start = OPEN if hour == 9 else 18*3600 + 55*60
            book = TargetBook(Trial("x", 0, 60, 4))
            book.step(start, 100., 100.22, BUY, 100., low=100., high=100.)
            self.assertAlmostEqual(book.active[0].target, 113.10)
            for n in (elapsed-1, elapsed):
                book.step(start+n*60, 102., 102.22, None, 102., low=102., high=102.)
                self.assertEqual(len(book.active), int(n < elapsed))
            self.assertEqual(book.ledger[0]["reason"], "time")

    def test_lagged_spread_never_uses_current_candle(self):
        rows = np.array([(0,20), (60,24), (120,35), (240,27)],
                        dtype=[("time","i8"),("spread","i4")])
        self.assertEqual(lagged_proxy(rows), {60:.21,120:.25})
        rows["spread"][2] = 1000
        self.assertEqual(lagged_proxy(rows), {60:.21,120:.25})

    def test_costs_follow_executable_side_and_are_charged_once(self):
        for plan, spread in ((BUY,.22),(SELL,.32)):
            book = TargetBook(Trial("control"), proxy={OPEN:.22,OPEN+1800:.32})
            book.step(OPEN,100.,100.,plan,100.,low=100.,high=100.)
            book.step(OPEN+1800,100.,100.,None,100.,low=100.,high=100.)
            t = book.ledger[0]
            self.assertAlmostEqual(t["friction"], (.27+spread)*t["lots"])
            self.assertAlmostEqual(t["usd"], -t["friction"])

    def test_calendar_restarts_at_other_fixed_spreads(self):
        for spread in (.16,.32):
            book = TargetBook(Trial("control"))
            book.step(OPEN,100.,100.+spread,BUY,100.,low=100.,high=100.)
            book.step(OPEN+1800,102.,102.+spread,None,102.,low=102.,high=102.)
            row, = calendar_windows(book.ledger,[0],31,spread=spread)
            self.assertAlmostEqual(book.balance, row["end_usd"], places=6)
            with self.assertRaises(ValueError):
                calendar_windows(book.ledger,[0],31)


if __name__ == "__main__":
    unittest.main()
