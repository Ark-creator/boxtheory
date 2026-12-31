"""Synthetic execution, risk and price-history checks. No terminal access."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_adaptive_rules import AdaptiveBook, ClosedATR, EXPERIMENTS, tier
from test_m1_adds_rules import CASES, OPEN, candle, clock, plan, step


RULES = {e.code: e for e in EXPERIMENTS}
MONDAY = 3*1440


def account(code, strong=(), atr=lambda _: 1., **options):
    return AdaptiveBook(CASES["L21"], RULES[code], set(), {OPEN+i*60 for i in strong},
                        atr, **options)


def mark(book, minute, price, side=1):
    bid = price if side > 0 else round(price-.20, 2)
    book.step(OPEN+60*minute, bid, round(bid+.20, 2), None, bid, low=bid, high=bid)


class Budgets(unittest.TestCase):
    def test_tiers_and_actual_size(self):
        for name, expected in (("Base", (2, 2, 2, 2)), ("R03", (1, 2, 2, 2)),
                               ("R04", (1, 2, .75, .5)), ("R10", (1, 2, .75, .5))):
            self.assertEqual(tuple(tier(RULES[name], strong, n) for strong, n in
                                   ((False, 0), (True, 0), (True, 1), (True, 3))), expected)
        for strong, lots in (((), 2.88), ((0,), 5.76)):
            b = account("R03", strong)
            candle(b, 0, 100.)
            self.assertEqual(b.active[0].lots, lots)
            self.assertEqual(b.risk_pct, 2.)

    def test_streak_carries_across_days_but_a_winner_resets_it(self):
        b = account("R04", (0, MONDAY, MONDAY+2, MONDAY+4))
        candle(b, 0, 100.)
        mark(b, 1, 97.)
        previous = b.balance
        candle(b, MONDAY, 100.)
        self.assertEqual((b.opening, b.losses, b.streak, b.active[0].tier), (previous, 0, 1, .75))
        mark(b, MONDAY+1, 97.)
        candle(b, MONDAY+2, 100.)
        self.assertEqual((b.streak, b.active[0].tier), (2, .5))
        mark(b, MONDAY+3, 114.)
        candle(b, MONDAY+4, 100.)
        self.assertEqual((b.streak, b.losses, b.active[0].tier), (0, 1, 2.))
        self.assertEqual([r["tier"] for r in b.ledger], [2., .75, .5])

    def test_three_percent_combined_and_day_floor_are_separate(self):
        b = account("R05", (0,))
        self.assertEqual(candle(b, 0, 100.), "opened")
        self.assertEqual(candle(b, 1, 102.), "opened")
        self.assertAlmostEqual(b.active[1].book_pct, 2.99808)
        self.assertEqual(candle(b, 2, 104.), "combined")
        self.assertEqual((b.entries, b.peak_open), (2, 2))
        b = account("R05", (0,))
        for i in (0, 2):
            candle(b, i, 100.)
            mark(b, i+1, 97.)
        self.assertGreater(b.balance, 970.)
        self.assertEqual(candle(b, 4, 100.), "day_floor")
        self.assertEqual((b.entries, len(b.active)), (2, 0))
        self.assertEqual(candle(b, MONDAY, 100.), "opened")
        self.assertEqual(b.active[0].tier, .5)
        self.assertGreaterEqual(b.active[0].projected, -3.)


class Refresh(unittest.TestCase):
    def replay(self, *quotes, signal=None, **options):
        b = account("R08", clock=clock((0, 100.), *quotes), pre=150, wire=250, **options)
        step(b, signal=signal or plan())
        return b

    def test_unchanged_and_large_bid_or_ask_changes(self):
        b = self.replay((150, 100.), (399, 100.3))
        self.assertFalse(b.requests[0]["refresh"])
        self.assertEqual((b.active[0].entry_ms, len(b.requests)), (400, 1))
        for change in ((150, 100., 100.31), (150, 99.89, 100.20)):
            b = self.replay(change)
            self.assertFalse(b.active)
            self.assertEqual(b.trace[0]["decision"], "outside_tolerance")
        # At ATR 1.50 the cap is .075 even though the hard cap is .10.
        b = self.replay((100, 100.08), signal=replace(plan(), atr=1.5))
        self.assertEqual(b.trace[0]["decision"], "outside_tolerance")

    def test_reprice_once_at_dispatch_then_freeze_until_arrival(self):
        b = self.replay((90, 100.10), (390, 100.90), (401, 101.))
        a, r = b.requests
        self.assertEqual((a["status"], r["status"]), ("quote_changed", "filled"))
        self.assertEqual((r["decision_ms"], r["send_ms"], r["arrival_ms"]), (150, 150, 400))
        self.assertEqual((a["lots"], r["lots"]), (2.88, 2.80))
        p = b.active[0]
        self.assertTrue(p.refreshed)
        self.assertEqual((p.stop, p.target, p.lots), (97., 113.5, 2.80))
        self.assertAlmostEqual(p.entry, 101.2)
        self.assertGreater(p.actual_pct, p.tier)
        self.assertEqual(b.entries, 1)

    def test_extra_preflight_failure_no_third_attempt(self):
        b = self.replay((120, 100.05), (250, 100.06), extra=100)
        self.assertEqual([r["status"] for r in b.requests], ["quote_changed"]*2)
        self.assertEqual((b.entries, b.pre), (0, 150))
        b = self.replay((120, 100.05), (251, 100.06), extra=100)
        self.assertEqual(b.active[0].entry_ms, 500)
        with self.assertRaises(ValueError):
            self.replay((120, 100.05), extra=-1)

    def test_no_refresh_for_an_add_or_release_of_adverse_fill_risk(self):
        tape = clock((0, 100.), (200, 100.1), (60000, 103.), (60100, 103.05))
        for code, expected in (("R06", "quote_changed"), ("R08", "combined")):
            b = account(code, (0,), clock=tape, pre=150, wire=250)
            step(b, 0, plan())
            step(b, 1, plan(103.))
            self.assertEqual(b.trace[-1]["decision"], expected)
            self.assertEqual(b.entries, 1)
            self.assertFalse(any(r["refresh"] for r in b.requests))


class VolatilityTrail(unittest.TestCase):
    def test_closed_true_range_rejects_gaps_and_excludes_current_candle(self):
        m = np.zeros(18, dtype=[("time", "i8"), ("high", "f8"), ("low", "f8"), ("close", "f8")])
        m["time"] = OPEN + 60*np.arange(-15, 3)
        m["high"], m["low"], m["close"] = 101., 99., 100.
        m["close"][0] = 98.
        m["low"][0] = 98.
        m["high"][15:] = 500.
        atr = ClosedATR(m)
        self.assertAlmostEqual(atr(OPEN), 29./14)
        self.assertGreater(atr(OPEN+60), 20.)
        with self.assertRaises(ValueError):
            atr(OPEN-60)
        m["time"][0] -= 60
        with self.assertRaises(ValueError):
            ClosedATR(m)(OPEN)

    def test_trigger_and_monotonic_stop_on_executable_side(self):
        for side in (1, -1):
            b = account("R07")
            b.step(OPEN, 100., 100.2, plan(side=side), 100., low=100., high=100.)
            p = b.active[0]
            risk = p.risk
            trigger = p.entry+side*1.5*risk
            mark(b, 1, trigger-side*.01, side)
            self.assertEqual(b.trail_updates, 0)
            mark(b, 2, trigger, side)
            self.assertAlmostEqual(p.stop, trigger-side*2.)
            mark(b, 3, trigger+side*.60, side)
            mark(b, 4, trigger, side)
            self.assertAlmostEqual(p.stop, trigger-side*1.40)
            self.assertEqual((p.risk, b.trail_updates), (risk, 2))
            mark(b, 5, p.stop, side)
            self.assertGreater(b.ledger[0]["usd"], 0.)

    def test_no_trailing_without_cost_cover_or_target_clearance(self):
        b = account("R07", atr=lambda _: 2.4)
        candle(b, 0, 100.)
        mark(b, 1, 105.25)  # Stop 100.45 would not cover the remaining .17.
        mark(b, 2, 112.90)  # Target 113.00 is too close.
        self.assertEqual(b.trail_updates, 0)
        mark(b, 3, 105.27)
        self.assertAlmostEqual(b.active[0].stop, 100.47)
        mark(b, 4, 100.47)
        self.assertEqual((b.ledger[0]["usd"], b.losses, b.streak), (0., 0, 0))

    def test_each_ticket_trails_independently_on_double_pass(self):
        calls = []
        tape = clock((0, 100.), (60000, 102.), (120000, 106.), (121000, 103.9))
        b = account("R07", clock=tape, atr=lambda t: calls.append(t) or 1.)
        for i, bid in enumerate((100., 102., 106.)):
            step(b, i, plan(bid))
        self.assertEqual(calls, [OPEN+120])
        self.assertEqual((b.trail_updates, b.trailing_exits), (1, 1))
        self.assertEqual(b.ledger[0]["opened"], OPEN)
        self.assertEqual(len(b.active), 2)
        self.assertTrue(all(p.stop == p.original_sl for p in b.active))


if __name__ == "__main__":
    unittest.main()
