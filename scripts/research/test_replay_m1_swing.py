"""Synthetic broker-clock tests for book state, execution order and risk."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_setups import Setup
from replay_m1_swing import Book, Position, Rules, first_exit, prices, stats


BUY = Setup(1, 2, 97.009, 0, 100, 100)
SELL = Setup(-1, 2, 102.991, 0, 100, 100)
OPEN = 9 * 3600


def bar(book, offset, plan=BUY, price=100, low=None, high=None):
    book.step(OPEN + offset * 60, price, price + .2, plan, price,
              low=price if low is None else low, high=price if high is None else high)


class M1SwingTests(unittest.TestCase):
    def setUp(self):
        self.book = Book(Rules(True, 2., 15), 2, 1)

    def test_long_short_quotes_and_grid(self):
        self.assertEqual(prices(BUY, 100, 100, 100.2, 2), (100.2, 97, 106.6))
        self.assertEqual(prices(SELL, 100, 100, 100.2, 2), (100, 103, 94))
        self.assertEqual(prices(BUY, 100, 100.6, 100.8, 2), "drift")
        self.assertEqual(prices(SELL, 100, 100, 100.4, 2), "spread")
        self.assertEqual(prices(Setup(1, 2, 91), 100, 100, 100.2, 2), "distance")
        self.assertEqual(prices(Setup(1, 2, 97, 103), 100, 100, 100.2, 2), "obstacle")
        self.assertEqual(prices(Setup(-1, 2, 103, 96), 100, 100, 100.2, 2)[2], 96.1)

    def test_only_add_after_winner_and_new_candle(self):
        book = self.book
        bar(book, 0)
        bar(book, 2, price=102)
        bar(book, 3, price=99)
        bar(book, 4, SELL, 102)
        bar(book, 5, price=102)
        bar(book, 8, price=104)
        self.assertEqual(book.skips, {"spacing": 1, "no_add": 2, "full": 1})
        self.assertEqual([p.added for p in book.active], [False, True])
        bar(book, 15, None, 100)
        self.assertEqual(len(book.active), 1)
        self.assertTrue(book.active[0].added)
        bar(book, 20, None, 101)
        self.assertEqual([t["reason"] for t in book.ledger], ["time", "time"])
        self.assertEqual(len(book.active), 0)

    def test_three_losses_block_and_reset(self):
        for minute in (0, 3, 6, 9):
            bar(self.book, minute, low=96)
        self.assertEqual(self.book.losses, 3)
        self.assertEqual(self.book.skips["daily"], 1)
        bar(self.book, 1440)
        self.assertEqual(self.book.entries, 1)
        self.assertEqual(self.book.losses, 0)

    def test_eight_entries_cap(self):
        for minute in range(0, 27, 3):
            bar(self.book, minute, SELL, high=100, low=90)
        self.assertEqual(len(self.book.ledger), 8)
        self.assertEqual(self.book.skips["daily"], 1)

    def test_stop_first_for_ambiguous_candles_and_costs(self):
        bar(self.book, 0, high=110, low=95)
        row = self.book.ledger[0]
        self.assertEqual(row["reason"], "tie_stop")
        self.assertAlmostEqual(row["r"], (97 - 100.3 - .17) / 3.3)
        self.assertAlmostEqual(stats(self.book.ledger)["closed_drawdown_r"], -row["r"], places=5)

    def test_short_exits_on_ask_and_uses_adverse_gap(self):
        bar(self.book, 0, SELL, low=93.9)
        self.assertFalse(self.book.ledger)
        bar(self.book, 1, None, 105)
        self.assertAlmostEqual(self.book.ledger[0]["r"], (99.9 - 105.2 - .17) / 3.1)

    def test_delay_skips_earlier_extremes_and_uses_quote_order(self):
        bid = np.array([96, 100, 109, 96], float)
        self.book.step(OPEN, bid, bid + .2, BUY, 100, attempt=1)
        self.assertEqual(self.book.ledger[0]["reason"], "target")
        self.book.step(OPEN + 300, bid, bid + .2, BUY, 100, attempt=None)
        self.assertEqual(self.book.skips["expired"], 1)

    def test_no_same_minute_reversal(self):
        bar(self.book, 0)
        bar(self.book, 4, SELL, 108)
        self.assertEqual(self.book.ledger[0]["reason"], "target")
        self.assertFalse(self.book.active)
        self.assertEqual(self.book.skips["spacing"], 1)

    def test_exits_during_delay_block_add_and_later_stop_does_not(self):
        for path, size in [([95., 102.], 0), ([102., 102., 96.], 2)]:
            book = Book(Rules(True, 2., 15), 2, 1)
            bar(book, 0)
            bid = np.array(path)
            book.step(OPEN + 180, bid, bid + .2, BUY, 102., attempt=1)
            self.assertEqual(len(book.ledger), size or 1)
            self.assertEqual(book.entries, size or 1)
            self.assertFalse(book.active)

    def test_time_exit_uses_first_quote(self):
        pos = Position(1, 100, 97, 106, OPEN, False)
        bid = np.array([101., 107.])
        self.assertEqual(first_exit(pos, bid, bid + .2, True), (0, 101, "time"))
        bar(self.book, 0)
        bar(self.book, 15, None, high=110, low=96)
        self.assertEqual(self.book.ledger[0]["reason"], "time")

    def test_slow_accepts_horizontal_with_fast_touch(self):
        bar(self.book, 0, Setup(1, 2., 97., 0, 100, 50))
        bar(self.book, 1, Setup(1, 2., 97., 0, 100, 50, 1))
        self.assertEqual(self.book.skips["fast_only"], 1)
        self.assertEqual(len(self.book.active), 1)


if __name__ == "__main__":
    unittest.main()
