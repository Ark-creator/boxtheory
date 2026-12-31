"""Calendar restarts, concurrent exposure and bounds on doubled capital."""
import sys
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_calendar import DAY, EPOCH, calendar_windows
from m1_group import GroupBook
from test_m1_managed import BUY, OPEN, SELL


def day(text):
    return (date.fromisoformat(text) - EPOCH).days


def ticket(entry=100., stop=98., tp=120., exit_price=110.):
    return dict(opened=OPEN, closed=OPEN+60, side=1, entry=entry, tp=tp, original_sl=stop,
                exit=exit_price, reason="time", lots=1., planned=entry-stop+.17,
                usd=exit_price-entry-.07, partial_lots=0., partial_usd=0.)


def example(start):
    book = GroupBook("independent")
    for i in range(start, 3):
        t = i * DAY + OPEN
        book.step(t, 100., 100.22, BUY, 100., low=100., high=100.)
        if i != 1:
            book.step(t+60, 101., 101.22, None, 101., low=100., high=111.)
        else:
            # A losing buy is active as the sell opens. Both are still open
            # when the next buy enters, then all three stop during that bar.
            book.step(t+60, 99.5, 99.72, SELL, 99.5, low=99.5, high=99.5)
            book.step(t+120, 100.75, 100.97, replace(BUY, stop=98.), 100.75, low=96., high=104.)
    return book


class CalendarTest(unittest.TestCase):
    def test_fresh_sizing_matches_direct_replays_with_overlapping_positions(self):
        original = example(0)
        self.assertEqual(len(original.ledger), 5)
        rows = calendar_windows(original.ledger, [0, 1, 2], 36)
        self.assertEqual(len(rows), 3)
        for i, row in enumerate(rows):
            other = example(i)
            self.assertEqual(row["trades"], len(other.ledger))
            self.assertAlmostEqual(row["end_usd"], other.balance, places=6)
            self.assertAlmostEqual(row["peak_closed_usd"], other.closed_peak, places=6)
            self.assertGreaterEqual(row["target_bound_usd"], row["peak_closed_usd"])
            self.assertFalse(row["doubled"])

    def test_end_exclusive_and_zero_trade_starts(self):
        trade = ticket()
        trade.update(opened=31*DAY+OPEN, closed=31*DAY+OPEN+60)
        rows = calendar_windows([trade], [0, 1, 31, 32], 59)
        self.assertEqual([(r["months"], r["start"], r["trades"]) for r in rows],
                         [(1, "1970-01-01", 0), (1, "1970-01-02", 1),
                          (1, "1970-02-01", 1), (2, "1970-01-01", 1)])
        self.assertEqual(rows[0]["end_usd"], 1000.)
        self.assertEqual(rows[-1]["end_usd"], round(1000 + 2.30*9.93, 6))
        self.assertEqual(rows[-1]["target_bound_usd"], 1046.)
        self.assertEqual(calendar_windows([], [0], 30), [])

    def test_clipped_calendar_month_uses_original_anniversary(self):
        for year, last in ((2024, "29"), (2026, "28")):
            start = day(f"{year}-01-31")
            rows = calendar_windows([], [start], day(f"{year}-03-31"))
            self.assertEqual([r["end_exclusive"] for r in rows],
                             [f"{year}-02-{last}", f"{year}-03-31"])

    def test_rejects_ambiguous_intraday_target_but_detects_closed_target(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            calendar_windows([ticket(tp=1000.)], [0], 31)
        row, = calendar_windows([ticket(tp=1000., exit_price=600.)], [0], 31)
        self.assertTrue(row["doubled"])
        self.assertGreater(row["end_usd"], 2000.)

    def test_rejects_failed_sizing_margin_and_possible_stopout(self):
        for expected, trade in (
            ("volume", ticket(entry=1000., stop=1., tp=1010., exit_price=1005.)),
            ("margin", ticket(entry=200000., stop=199999., tp=200002., exit_price=200001.)),
            ("stop-out", ticket(entry=999., stop=997., tp=1001., exit_price=1.)),
        ):
            with self.subTest(expected=expected), self.assertRaisesRegex(ValueError, expected):
                calendar_windows([trade], [0], 31)

    def test_invalid_source_path_is_not_silently_resized(self):
        for change in (dict(partial_lots=.1), dict(reason="group"), dict(closed=DAY),
                       dict(planned=1.), dict(usd=9.), dict(tp=float("nan")), dict(friction=.56)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                calendar_windows([ticket() | change], [0], 31)
        with self.assertRaises(ValueError):
            calendar_windows([ticket(), ticket()], [0], 31)
        for dates in ([1, 0], [1, 1], [31]):
            with self.assertRaises(ValueError):
                calendar_windows([], dates, 31)


if __name__ == "__main__":
    unittest.main()
