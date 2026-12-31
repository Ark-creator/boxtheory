"""Synthetic checks of entry gates and group exits at the first quote of a minute."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_group import GroupBook
from m1_overlap import OverlapBook
from m1_sizing import replay as replay_book
from test_m1_managed import BUY, SELL, OPEN, replay


def step(book, minutes, bid, plan=None):
    """Hold the quote constant within the minute and pass the drift check."""
    book.step(OPEN + minutes * 60, bid, round(bid + .20, 8), plan, bid, low=bid, high=bid)


def simulate(book, path, plans, ordered=False, delay=0):
    def bridge(m, signals, rules, a, b, **opts):
        return replay_book(book, m, signals, a, b, **opts)
    return replay(path, plans, engine=bridge, ordered=ordered, delay=delay)


class EntryTests(unittest.TestCase):
    def test_defaults_and_invalid_configuration(self):
        book = GroupBook()
        self.assertEqual((book.mode, book.group_r, book.slots, book.daily_limit), ("selective", 0., 10, 10))
        self.assertEqual((book.rules.reward, book.risk_pct, book.leverage), (3, .5, 500))
        for bad in ({"mode": "bad"}, {"group_r": -.5}, {"group_r": .75}):
            with self.assertRaises(ValueError):
                GroupBook(**bad)

    def test_single_admits_an_early_hedge_and_strong_needs_half_r_for_adds(self):
        single = GroupBook(mode="single")
        step(single, 0, 100., BUY)
        step(single, 1, 100., replace(SELL, period=-1))
        step(single, 2, 101., BUY)
        self.assertEqual([p.side for p in single.active], [1, -1])
        strong = GroupBook(mode="strong")
        step(strong, 0, 100., BUY)
        step(strong, 1, 102.20, BUY)
        self.assertEqual(len(strong.active), 1)
        step(strong, 2, 102.21, BUY)
        self.assertEqual(len(strong.active), 2)

    def test_half_planned_risk_threshold_both_directions_and_signal_types(self):
        # The buy's net gain per ounce is bid - 100.47, with 3.47 planned loss.
        # The sell's net gain per ounce is 99.53 - bid, with 3.27 planned loss.
        for mode, sign in (("selective", 1), ("drawdown", -1)):
            for first, other, zero, unit in ((BUY, SELL, 100.47, 3.47), (SELL, BUY, 99.53, 3.27)):
                for period in (100, -1):
                    for gap in (-.01, 0., .01):
                        bid = round(zero + first.side * sign * (.5 * unit + gap), 6)
                        plan = replace(other, stop=bid - other.side * 3, period=period)
                        with self.subTest(mode=mode, side=first.side, period=period, bid=bid):
                            book = GroupBook(mode=mode)
                            step(book, 0, 100., first)
                            step(book, 1, bid, plan)
                            self.assertEqual(len(book.active), 1 + int(gap >= 0))

    def test_every_ticket_must_qualify_and_no_further_adds_to_mixed_book(self):
        for mode, partial, all_clear in (("selective", 102.4, 103.4), ("drawdown", 99., 98.6)):
            with self.subTest(mode=mode):
                book = GroupBook(mode=mode)
                step(book, 0, 100., BUY)
                step(book, 1, 101., replace(BUY, stop=98.))
                self.assertEqual(len(book.active), 2)
                step(book, 2, partial, replace(SELL, stop=partial+3))
                self.assertEqual(len(book.active), 2)
                step(book, 3, all_clear, replace(SELL, stop=all_clear+3, period=-1))
                self.assertEqual([p.side for p in book.active], [1, 1, -1])
                for i, plan in enumerate((BUY, SELL, replace(BUY, period=-1)), 4):
                    step(book, i, all_clear, replace(plan, stop=all_clear-plan.side*3))
                self.assertEqual(len(book.active), 3)

    def test_only_regular_signals_can_start_or_add_to_same_side(self):
        for mode in ("selective", "drawdown"):
            book = GroupBook(mode=mode)
            swing = replace(BUY, period=-1)
            step(book, 0, 100., swing)
            self.assertFalse(book.active)
            step(book, 1, 100., BUY)
            step(book, 2, 100.47, swing)
            step(book, 3, 100.46, BUY)
            self.assertEqual(len(book.active), 1)
            step(book, 4, 100.47, BUY)
            step(book, 5, 100.50, BUY)
            self.assertEqual([p.opened for p in book.active], [OPEN+60, OPEN+240])

    def test_disabled_group_matches_previous_policies(self):
        path = [(100., 100.6), (100.6,), (100.6,), (102.,), (104., 113.)]
        plans = {1: BUY, 2: BUY, 3: replace(SELL, period=-1)}
        for mode in ("independent", "covered", "swing"):
            for ordered in (False, True):
                old = OverlapBook(3, mode, 1, slots=10)
                new = GroupBook(mode=mode, group_r=0.)
                self.assertEqual(simulate(old, path, plans, ordered), simulate(new, path, plans, ordered))


class GroupExitTests(unittest.TestCase):
    def test_group_closes_before_any_new_order_and_ignores_later_stops(self):
        for mode in ("covered", "independent", "swing", "selective", "drawdown", "single", "strong"):
            for ordered in (False, True):
                with self.subTest(mode=mode, ordered=ordered):
                    book = GroupBook(mode=mode, group_r=.5)
                    path = [(100., 102.3), (102.3, 104.), (104., 96.)]
                    plans = {1: BUY, 2: replace(BUY, stop=99.3), 3: replace(BUY, stop=101.)}
                    result, rows = simulate(book, path, plans, ordered)
                    self.assertEqual(result["exits"], {"group": 2})
                    self.assertEqual(sum(result["skipped"].values()), 1)
                    self.assertTrue(all(t["closed"] == OPEN+120 for t in rows))
                    self.assertTrue(all(abs(t["exit"] - 103.9) < 1e-9 for t in rows))
                    self.assertAlmostEqual(sum(t["usd"] for t in rows), book.balance-1000)

    def test_equal_size_hedge_cannot_profit_from_different_quotes(self):
        for ordered in (False, True):
            book = GroupBook(mode="independent", group_r=.25)
            path = [(100.,), (100.,), (100., 102., 98.), (112.,)]
            result, rows = simulate(book, path, {1: BUY, 2: replace(SELL, stop=103.19)}, ordered)
            self.assertEqual(rows[0]["lots"], rows[1]["lots"])
            self.assertEqual(result["exits"], {"stop": 1, "target": 1})

    def test_unequal_lots_use_common_bid_and_ask_and_count_losing_exit(self):
        book = GroupBook(mode="independent", group_r=.25)
        step(book, 0, 100., BUY)
        step(book, 1, 103., replace(SELL, stop=108.5))
        long, short = book.active
        self.assertGreater(long.lots, short.lots)
        step(book, 2, 103.10)
        self.assertFalse(book.active)
        self.assertEqual(book.losses, 1)
        self.assertEqual([t["reason"] for t in book.ledger], ["group", "group"])
        self.assertAlmostEqual(book.balance-1000, 2.63 * long.lots - .57 * short.lots)
        group, = book.groups
        self.assertEqual((group["buys"], group["sells"], group["losses"]), (1, 1, 1))
        self.assertAlmostEqual(group["net_usd"], book.balance-1000)
        self.assertAlmostEqual(group["threshold"], .25 * (long.planned + short.planned))

    def test_planned_risk_threshold_includes_all_costs(self):
        for cost, threshold in ((1, 102.205), (2, 102.61)):
            book = GroupBook(mode="independent", group_r=.5, cost=cost)
            step(book, 0, 100., BUY)
            step(book, 1, 100., BUY)
            step(book, 2, threshold-.01)
            self.assertEqual(len(book.active), 2)
            step(book, 3, threshold)
            self.assertFalse(book.active)
            self.assertAlmostEqual(book.balance-1000, .5 * sum(t["planned"] for t in book.ledger))

    def test_first_tick_independent_of_delayed_or_expired_entry_attempt(self):
        for attempt in (1, None):
            book = GroupBook(mode="independent", group_r=1.)
            step(book, 0, 100., BUY)
            step(book, 1, 100., BUY)
            bids = np.array([104., 96.])
            book.step(OPEN+120, bids, bids+.20, None, 100., attempt=attempt)
            self.assertEqual([t["reason"] for t in book.ledger], ["group", "group"])

    def test_no_tick_defers_exit_and_drops_signal_without_inventing_a_quote(self):
        book = GroupBook(mode="independent", group_r=.25)
        step(book, 0, 100., BUY)
        step(book, 1, 100., BUY)
        book.step(OPEN+1800, np.array([]), np.array([]), SELL, 100., attempt=None)
        self.assertEqual(len(book.active), 2)
        self.assertEqual(book.skips["expired"], 1)
        step(book, 31, 105.)
        self.assertEqual([t["reason"] for t in book.ledger], ["time", "time"])

    def test_intraminute_gain_does_not_trigger_a_group_exit(self):
        for ordered in (False, True):
            book = GroupBook(mode="independent", group_r=.25)
            path = [(100.,), (100.,), (100., 105., 96.)]
            result, _ = simulate(book, path, {1: BUY, 2: BUY}, ordered)
            self.assertEqual(result["exits"], {"stop": 2})

    def test_opening_brackets_and_expiry_take_priority_and_survivor_stays_open(self):
        for minute, bid, reason in ((2, 110., "target"), (30, 104., "time"), (2, 97.30, "stop")):
            book = GroupBook(mode="independent", group_r=.25)
            step(book, 0, 100., BUY)
            step(book, 1, 100.6, replace(BUY, stop=97.6))
            step(book, minute, bid)
            self.assertEqual([t["reason"] for t in book.ledger], [reason])
            self.assertEqual(len(book.active), 1)


if __name__ == "__main__":
    unittest.main()
