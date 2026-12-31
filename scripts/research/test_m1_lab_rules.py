"""Offline signal and ticket tests on synthetic M1 and higher-timeframe bars."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_execution_data import DAY, frames, label
from m1_execution_study import engine
from m1_history_extension import DTYPE
from m1_lab_rules import MODELS, LabBook, compose
from m1_setups import Setup

MONDAY = label("2026-02-16")
OPEN = MONDAY + 9 * 3600
MODELS_BY_NAME = {model.name: model for model in MODELS}


def synthetic():
    """Use a trending Monday with known impulses and a choppier Tuesday."""
    days = np.arange(MONDAY - 14*DAY, MONDAY + 2*DAY, DAY)
    days = days[(days // DAY + 3) % 7 < 5]
    t = (days[:, None] + np.arange(60, 1438)*60).ravel()
    m = np.zeros(len(t), dtype=DTYPE)
    p = 3000. + np.arange(len(t))*.01
    m["time"], m["open"], m["close"] = t, p, p+.03
    m["low"], m["high"], m["spread"], m["tick_volume"] = p-.25, p+.25, 20, 1
    # The first impulse enlarges each opening range. Only the second can break it.
    for hour in (5, 9, 14):
        k = t.searchsorted(MONDAY + hour*3600 + 29*60)
        for j, move in ((k, .55), (k+1, 1.)):
            m["close"][j], m["high"][j], m["low"][j] = p[j]+move, p[j]+move+.04, p[j]-.05
    start = t.searchsorted(MONDAY + DAY)
    rng = np.random.default_rng(1265)
    op = p[start] + np.cumsum(rng.normal(.04, .6, len(t)-start))
    cl = op + rng.normal(.04, .65, len(op))
    m["open"][start:], m["close"][start:] = op, cl
    m["high"][start:] = np.maximum(op, cl) + rng.uniform(.01, .4, len(op))
    m["low"][start:] = np.minimum(op, cl) - rng.uniform(.01, .4, len(op))
    return m


def study(minutes, end=MONDAY+2*DAY):
    bars = frames(minutes[minutes["time"] < end], MONDAY)
    plans, hot = compose(engine(bars, end))
    return bars["M1"], plans, hot


class Signals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = synthetic()
        cls.m, cls.plans, cls.hot = study(cls.raw)

    def test_all_models_and_additions_preserve_core(self):
        self.assertEqual(len(MODELS), 34)
        self.assertEqual(set(self.plans), set(MODELS_BY_NAME))
        self.assertTrue(all(self.plans.values()))
        core, extra = self.plans["E06"], self.plans["L24"]
        self.assertEqual({i: extra[i] for i in core}, core)
        self.assertTrue(extra.keys() - core.keys())
        for i in extra.keys() - core.keys():
            self.assertEqual(extra[i].period, 5)
            self.assertGreaterEqual(self.m["time"][i] % DAY, 9*3600)

    def test_opening_range_includes_thirtieth_candle(self):
        monday = {i: p for i, p in self.plans["L17"].items() if self.m["time"][i] < MONDAY+DAY}
        self.assertEqual(len(monday), 3)
        for hour in (5, 9, 14):
            start = self.m["time"].searchsorted(MONDAY + hour*3600)
            self.assertNotIn(start+30, monday)
            breakout = monday[start+31]
            self.assertEqual(breakout.side, 1)
            self.assertEqual(breakout.level, self.m["high"][start:start+30].max())
            self.assertIn(int(self.m["time"][start+31]), self.hot)

    def assert_prefix(self, other, cutoff):
        m, plans, hot = other
        n = m["time"].searchsorted(cutoff, side="right")
        np.testing.assert_array_equal(m["time"][:n], self.m["time"][:n])
        self.assertEqual({t for t in hot if t <= cutoff}, {t for t in self.hot if t <= cutoff})
        for name, original in self.plans.items():
            with self.subTest(name=name, cutoff=cutoff):
                self.assertEqual({i: p for i, p in original.items() if i < n},
                                 {i: p for i, p in plans[name].items() if i < n})

    def test_future_and_incomplete_candles_cannot_change_a_decision(self):
        self.assert_prefix(study(self.raw, MONDAY+DAY), MONDAY+DAY-1)
        for t in (OPEN+31*60, MONDAY+DAY+12*3600, MONDAY+DAY+14*3600+13*60):
            changed = self.raw.copy()
            i = changed["time"].searchsorted(t)
            # Preserve the decision quote and recompute even the unfinished H1/H4/D1.
            changed["high"][i] += 50.
            changed["close"][i] = changed["high"][i]
            for key in ("open", "high", "low", "close"):
                changed[key][i+1:] += 150.
            self.assert_prefix(study(changed), t)


def enter(book, offset, bid, side=1, period=1, distance=3.):
    plan = Setup(side, 2., round(bid-side*distance, 2), period=period)
    book.step(OPEN+60*offset, bid, round(bid+.20, 2), plan, bid, low=bid, high=bid)
    return book.audit[-1]["decision"]


def mark(book, offset, price, side):
    """Specify the executable exit side directly, including ask for shorts."""
    bid = price if side > 0 else price-.20
    book.step(OPEN+60*offset, bid, bid+.20, None, bid, low=bid, high=bid)


class Tickets(unittest.TestCase):
    def test_l22_covers_costs_without_counting_a_win_or_daily_loss(self):
        for side, bid in ((1, 4300.), (-1, 4300.12)):
            for cost in (1, 2):
                with self.subTest(side=side, cost=cost):
                    b = LabBook(MODELS_BY_NAME["L22"], cost=cost)
                    self.assertEqual(enter(b, 0, bid, side), "opened")
                    p = b.active[0]
                    trigger = p.entry + side*1.5*p.risk
                    mark(b, 1, trigger-side*.01, side)
                    self.assertEqual(p.stop, p.original_sl)
                    mark(b, 2, trigger, side)
                    self.assertAlmostEqual(side*(p.stop-p.entry), .17*cost)
                    mark(b, 3, p.stop, side)
                    self.assertFalse(b.active)
                    self.assertEqual((b.losses, b.trail_updates, b.trailing_exits), (0, 1, 1))
                    trade = b.ledger[0]
                    self.assertEqual((trade["usd"], trade["r"]), (0., 0.))
                    self.assertAlmostEqual(b.balance, 1000.)

    def test_l23_trails_original_r_and_preserves_adverse_gaps(self):
        for side in (1, -1):
            with self.subTest(side=side):
                b = LabBook(MODELS_BY_NAME["L23"])
                enter(b, 0, 100., side, distance=3.01)
                p = b.active[0]
                initial = p.risk
                first = p.entry + side*2*initial
                mark(b, 1, first-side*.01, side)
                self.assertEqual(b.trail_updates, 0)
                mark(b, 2, first, side)
                # 1.5R falls halfway between grid prices. Round away from the quote.
                self.assertAlmostEqual(side*(first-p.stop), 1.5*initial+.005)
                old = p.stop
                mark(b, 3, first+side*.80, side)
                self.assertAlmostEqual(p.stop, old+side*.80)
                mark(b, 4, first, side)
                self.assertAlmostEqual(p.stop, old+side*.80)
                self.assertEqual((p.risk, b.trail_updates), (initial, 2))
                gap = p.stop-side*4.
                mark(b, 5, gap, side)
                self.assertAlmostEqual(b.ledger[0]["exit"], gap-side*.10)
                self.assertLess(b.ledger[0]["usd"], 0.)
                self.assertEqual(b.losses, 1)

    def test_expiry_and_targets_take_precedence_over_trailing(self):
        for offset, price, reason in ((60, 107., "time"), (1, 114., "target")):
            b = LabBook(MODELS_BY_NAME["L23"])
            enter(b, 0, 100.)
            mark(b, offset, price, 1)
            self.assertEqual((b.ledger[0]["reason"], b.trail_updates), (reason, 0))

    def test_intrabar_high_cannot_ratchet_and_target_must_have_room(self):
        b = LabBook(MODELS_BY_NAME["L23"])
        enter(b, 0, 100.)
        p = b.active[0]
        b.step(OPEN+60, 102., 102.2, None, 100., low=102., high=109.)
        self.assertEqual(p.stop, p.original_sl)
        mark(b, 2, p.target-.10, 1)
        self.assertEqual(b.trail_updates, 0)
        # The next minute opens above 2R and then trades through the new stop.
        b.step(OPEN+180, 107., 107.2, None, 107., low=101., high=108.)
        self.assertEqual((b.trail_updates, b.trailing_exits), (1, 1))
        self.assertAlmostEqual(b.ledger[0]["sl"], 102.05)
        self.assertAlmostEqual(b.ledger[0]["exit"], 101.95)

    def test_l24_supplement_requires_a_profitable_existing_position(self):
        b = LabBook(MODELS_BY_NAME["L24"])
        self.assertEqual(enter(b, 0, 100., period=5), "addition_only")
        self.assertEqual(enter(b, 1, 100., period=1), "opened")
        # Fill 100.30, stop 97.00, planned risk 3.47 and remaining exit cost .17.
        self.assertEqual(enter(b, 2, 103.93, period=5), "add_gain")
        self.assertEqual(enter(b, 3, 103.93, period=1), "add_gain")
        self.assertEqual(enter(b, 4, 103.94, side=-1), "opposing")
        self.assertEqual(enter(b, 5, 103.94, period=5), "opened")
        self.assertAlmostEqual(b.active[-1].min_prior_r, 1.)
        self.assertEqual(enter(b, 6, 105.), "add_gain")
        self.assertEqual((len(b.active), b.entries), (2, 2))

    def test_single_ticket_and_threshold_variants(self):
        # 101.34 is the first cent at or above 0.25R after charging exit costs.
        for name, expected in (("L19", "solo"), ("L20", "add_gain"), ("L21", "opened")):
            b = LabBook(MODELS_BY_NAME[name])
            enter(b, 0, 100.)
            self.assertNotEqual(enter(b, 1, 101.33), "opened")
            self.assertEqual(enter(b, 2, 101.34), expected)
            self.assertLessEqual(b.max_stop_budget_pct, .5000001)

    def test_margin_refusal_and_three_real_losses(self):
        b = LabBook(MODELS_BY_NAME["L22"])
        self.assertEqual((b.leverage, b.balance, b.risk_pct), (500, 1000., .5))
        # An oversized notional at unchanged stop distance must not consume a slot.
        self.assertEqual(enter(b, 0, 500000.), "margin")
        self.assertEqual((b.entries, b.peak_open, len(b.active)), (0, 0, 0))
        for n in (1, 3, 5):
            self.assertEqual(enter(b, n, 100.), "opened")
            mark(b, n+1, 96., 1)
            self.assertLess(b.ledger[-1]["realized_pct"], -.5)
        self.assertEqual(enter(b, 7, 100.), "daily")
        self.assertEqual((b.entries, b.losses), (3, 3))


if __name__ == "__main__":
    unittest.main()
