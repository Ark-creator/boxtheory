"""Synthetic bid/ask fixtures for the offline pending-order model."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_momentum import Momentum, MomentumBook
from m1_passive import prepare, fill
from m1_setups import Setup

OPEN = 9 * 3600
BUY = Setup(side=1, atr=2.05, stop=98., period=1)
SELL = Setup(side=-1, atr=2.05, stop=102.21, period=1)


class PassiveBook(MomentumBook):
    def __init__(self):
        super().__init__(Momentum("passive", momentum=3, add_r=.5))

    def enter(self, minute, plan, close, bid, ask):
        return fill(self, minute, plan, close, bid, ask, self.order)


def place(book, signal, quotes, offsets, *, attempt=0, close=100.):
    bids = np.array(quotes)
    asks = np.round(bids + .21, 2)
    times = 1000 * OPEN + np.array(offsets)
    q, order, reason = prepare(book, OPEN, signal, close, bids, asks, times, attempt)
    if order:
        book.order = order
        book.step(OPEN, bids, asks, signal, close, attempt=q)
    return q, order, reason


class PassiveTests(unittest.TestCase):
    def test_touch_and_delayed_submission(self):
        for signal in (BUY, SELL):
            s = signal.side
            quotes = [100 - s, 100., 100 - s*.21, 100 - s*.22]
            for last, expected in ((9999, 3), (10000, None)):
                book = PassiveBook()
                q, order, reason = place(book, signal, quotes, [50, 300, 600, last], attempt=1)
                self.assertEqual(q, expected)
                if expected is None:
                    self.assertEqual((order, reason), (None, "limit_expired"))
                    self.assertFalse(book.active)
                else:
                    self.assertEqual(reason, "limit_filled")
                    self.assertEqual(order.entry, 100. if s == 1 else 100.21)
                    self.assertEqual(order.lots, 2.30)
                    self.assertAlmostEqual(order.planned, 2.17 * 2.30)
                    self.assertAlmostEqual(book.margin(), order.entry * 2.30 / 500)
                    self.assertLessEqual(book.max_stop_budget_pct, .5)

    def test_limit_then_target_preserves_exit_slip_and_fee(self):
        for signal in (BUY, SELL):
            book = PassiveBook()
            quotes = [100., 100. - signal.side * .40, 100. + signal.side * 9.]
            q, order, _ = place(book, signal, quotes, [5, 150, 11_000])
            self.assertEqual(q, 1)
            self.assertFalse(book.active)
            row = book.ledger[0]
            self.assertEqual((row["entry"], row["reason"]), (order.entry, "target"))
            self.assertEqual((row["context"], row["min_prior_r"]), ("flat", None))
            self.assertAlmostEqual(row["usd"], (8 - .10 - .07) * 2.30)
            self.assertEqual((book.entries, book.peak_open), (1, 1))

    def test_gap_through_stop_still_fills(self):
        book = PassiveBook()
        q, order, _ = place(book, BUY, [100., 97.], [100, 200])
        self.assertEqual(q, 1)
        row = book.ledger[0]
        self.assertEqual((row["entry"], row["reason"]), (order.entry, "stop"))
        self.assertAlmostEqual(row["usd"], -3.17 * 2.30)
        self.assertGreater(-row["usd"], order.planned)

    def test_guards_and_rollover(self):
        book = PassiveBook()
        book.day, book.entries, book.losses = 0, 0, 3
        quotes, offsets = [100., 99.78], [100, 200]
        self.assertEqual(place(book, BUY, quotes, offsets)[2], "daily")
        book.losses, book.entries = 0, 10
        self.assertEqual(place(book, BUY, quotes, offsets)[2], "daily")
        book.entries, book.last_exit = 0, OPEN
        self.assertEqual(place(book, BUY, quotes, offsets)[2], "spacing")
        book.last_exit, book.day, book.losses = -1, -1, 3
        self.assertEqual(place(book, BUY, quotes, offsets)[0], 1)
        self.assertEqual((book.day, book.losses, book.entries), (0, 0, 1))

    def test_initial_and_projected_drift_and_margin(self):
        book = PassiveBook()
        quotes, offsets = [100., 99.78], [100, 200]
        for close in (99.4, 100.4):
            self.assertEqual(place(book, BUY, quotes, offsets, close=close)[2], "drift")
        book.leverage = .1
        self.assertEqual(place(book, BUY, quotes, offsets)[2], "margin")
        book.leverage = 500.
        self.assertEqual(place(book, replace(BUY, atr=1.5), quotes, offsets)[1].entry, 100.01)


if __name__ == "__main__":
    unittest.main()
