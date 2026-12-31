"""Synthetic long and short fixtures for the minute-open stop study."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_managed import Ticket
from m1_ratchet_rules import RatchetBook, candidate
from test_m1_adds_rules import CASES, OPEN, plan


def ticket(side):
    stop = 100. - side * 2.
    return Ticket(side, 100., stop, 100. + side*10., OPEN, False, stop, 1., 1., .2)


def account(style, side, *, m=None, lag=False, model="P11", cost=1):
    book = RatchetBook((model, "E0", style), CASES["L21"], set(), set(), lambda _: 1.,
                       m, lag=lag, log=True, cost=cost)
    book.step(OPEN, 100., 100.20, plan(side=side), 100., low=100., high=100.)
    return book, book.active[0]


def quote(book, p, offset, gain):
    """Put the executable side of the spread at a specified gain per ounce."""
    price = round(p.entry + p.side * gain, 2)
    bid = price if p.side == 1 else round(price - .20, 2)
    book.step(OPEN + 60*offset, bid, round(bid + .20, 2), None, bid, low=bid, high=bid)


class StopCandidates(unittest.TestCase):
    def test_exact_trigger_and_grid_on_both_sides(self):
        # Fees round toward profit. A fractional ATR stop rounds away from the mark.
        cases = [("T1", 1., .18), ("T2", 1., .18), ("T3", 1.5, 1.90),
                 ("T4", 2., 1.), ("T5", 1.25, .91)]
        for side in (1, -1):
            p = ticket(side)
            for style, trigger, distance in cases:
                with self.subTest(style=style, side=side):
                    mark = p.entry + side * trigger * p.risk
                    args = (.177, .546, p.entry + side * 1.)
                    self.assertIsNone(candidate(style, p, mark - side*.01, *args))
                    self.assertAlmostEqual(candidate(style, p, mark, *args), p.entry + side*distance)

    def test_cost_floor_and_broker_clearance(self):
        for side in (1, -1):
            p = ticket(side)
            self.assertIsNone(candidate("T3", p, 100.+side*3., .17, 1.42))
            self.assertIsNone(candidate("T5", p, 100.+side*3., .17, 1., 100.+side*.31))
            mark = p.target - side*.20
            stop = mark - side*.20
            self.assertTrue(RatchetBook.allowed(p, mark, stop))
            self.assertFalse(RatchetBook.allowed(p, mark, stop + side*.01))
            self.assertFalse(RatchetBook.allowed(p, mark + side*.01, stop))
            self.assertFalse(RatchetBook.allowed(p, mark, p.stop))
            self.assertFalse(RatchetBook.allowed(p, mark, p.stop - side*.01))


class RatchetExecution(unittest.TestCase):
    def test_conditional_trailing_keys_by_entry_time_not_the_update_time(self):
        for side in (1,-1):
            for enabled in (True,False):
                book,p = account("T4",side)
                book.trail_minutes = {OPEN} if enabled else {OPEN+60}
                quote(book,p,1,2*p.risk)
                self.assertEqual(book.trail_updates,int(enabled))
                self.assertEqual(p.stop!=p.original_sl,enabled)

    def test_t0_stays_fixed_and_t1_covers_modeled_exit_costs_once(self):
        for side in (1, -1):
            base, original = account("T0", side)
            quote(base, original, 1, 3*original.risk)
            self.assertEqual((original.stop, base.trail_updates), (original.original_sl, 0))
            for cost in (1, 2):
                book, p = account("T1", side, cost=cost)
                quote(book, p, 1, p.risk - .01)
                self.assertEqual(book.trail_updates, 0)
                quote(book, p, 2, p.risk)
                quote(book, p, 3, 2*p.risk)
                self.assertAlmostEqual(p.stop, p.entry + side*.17*cost)
                self.assertEqual(book.trail_updates, 1)
                quote(book, p, 4, .17*cost)
                self.assertEqual(book.ledger[-1]["reason"], "stop")
                self.assertAlmostEqual(book.ledger[-1]["usd"], 0.)

    def test_t2_steps_use_original_risk_and_executable_quote(self):
        for side in (1, -1):
            book, p = account("T2", side, model="P12")
            risk = p.risk
            for minute, (trigger, lock) in enumerate(((1., 0.), (1.5, .5), (2., 1.), (3., 2.)), 1):
                quote(book, p, 2*minute-1, trigger*risk-.01)
                self.assertEqual(book.trail_updates, minute-1)
                quote(book, p, 2*minute, trigger*risk)
                self.assertAlmostEqual(p.stop, p.entry + side*(.17 + lock*risk))
                self.assertEqual(p.risk, risk)
            stop = p.stop
            quote(book, p, 9, 2.5*risk)
            self.assertEqual((p.stop, book.trail_updates), (stop, 4))
            self.assertTrue(all(side*(x["new_sl"]-x["previous"]) > 0 for x in book.changes))

    def test_t3_t4_do_not_loosen_or_reprice_on_same_minute(self):
        for side in (1, -1):
            for style in ("T3", "T4"):
                book, p = account(style, side)
                book.manage(OPEN, 108. if side > 0 else 91.8, 108.2 if side > 0 else 92.)
                self.assertEqual(p.stop, p.original_sl)
                quote(book, p, 1, 2*p.risk)
                locked = p.stop
                bid = p.entry + side*3*p.risk - (.20 if side < 0 else 0.)
                book.manage(OPEN+60, bid, bid+.20)
                self.assertEqual(p.stop, locked)
                quote(book, p, 2, 2*p.risk+.50)
                quote(book, p, 3, 2*p.risk)
                self.assertAlmostEqual(p.stop, locked+side*.50)
                self.assertEqual(book.trail_updates, 2)

    def test_t5_uses_only_previous_three_bars_and_current_short_spread(self):
        for side in (1, -1):
            m = np.zeros(6, dtype=[("time", "i8"), ("high", "f8"), ("low", "f8")])
            m["time"] = OPEN + 60*np.arange(6)
            # The earlier, current and future bars all contain disqualifying extrema.
            m["low"], m["high"] = 50., 150.
            if side > 0:
                m["low"][1:4] = [102.95, 102.25, 103.33]
                m["high"][1:4] = m["low"][1:4] + .5
                expected = 102.10
            else:
                m["high"][1:4] = [97.15, 97.25, 97.10]
                m["low"][1:4] = m["high"][1:4] - .5
                expected = 97.60  # 97.25 bid high + .20 spread + .15 ATR buffer
            book, p = account("T5", side, m=m)
            quote(book, p, 4, 5.)
            self.assertAlmostEqual(p.stop, expected)
            self.assertEqual(book.changes[0]["minute"], OPEN+240)

    def test_delayed_update_waits_a_minute_and_rechecks_clearance(self):
        for side in (1, -1):
            for retrace in (True, False):
                book, p = account("T1", side, lag=True)
                quote(book, p, 1, p.risk)
                self.assertEqual(p.stop, p.original_sl)
                self.assertAlmostEqual(p.waiting_sl, p.entry+side*.17)
                quote(book, p, 2, .36 if retrace else .37)
                self.assertIsNone(p.waiting_sl)
                self.assertEqual(book.rejected_updates, int(retrace))
                self.assertEqual(book.trail_updates, int(not retrace))
                self.assertAlmostEqual(p.stop, p.original_sl if retrace else p.entry+side*.17)

    def test_opening_gap_or_expiry_precedes_pending_update(self):
        for side in (1, -1):
            for offset, reason in ((2, "stop"), (60, "time")):
                book, p = account("T1", side, lag=True)
                quote(book, p, offset-1, p.risk)
                quote(book, p, offset, -p.risk-.5 if offset==2 else p.risk)
                self.assertFalse(book.active)
                self.assertEqual((book.ledger[-1]["reason"], book.trail_updates), (reason, 0))


if __name__ == "__main__":
    unittest.main()
