"""Offline checks for buy-breakout confirmation, retests and sizing flags."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_adaptive_signals import classify
from m1_execution_data import DAY, frames
from m1_execution_study import engine, selections
from test_m1_lab_rules import MONDAY, OPEN, synthetic


DECISION = OPEN + 30*60


def study(minutes):
    result = engine(frames(minutes, MONDAY), MONDAY + 2*DAY)
    plans, hot = selections(result)
    return result, plans["E06"], hot


def setup():
    # The shared synthetic Monday breaks the opening range in its 09:29
    # candle. Make 09:30 retest that level and close bullish above it.
    raw = synthetic()
    k = raw["time"].searchsorted(DECISION)
    edge = raw["high"][k-31:k-1].max()
    raw["open"][k], raw["close"][k] = edge+.05, edge+.50
    raw["low"][k], raw["high"][k] = edge-.10, edge+.75
    return raw


class AdaptiveSignals(unittest.TestCase):
    def setUp(self):
        self.raw = setup()
        self.study, self.base, self.hot = study(self.raw)
        self.i = int(self.study.f.m["time"].searchsorted(DECISION))
        self.impulse = self.base[self.i]
        self.assertEqual((self.impulse.side, self.impulse.period), (1, 1))

    def test_next_close_gets_new_prices_and_its_own_flags(self):
        original = self.base.copy()
        confirmed, retest, strong, hot = classify(self.study, self.base)
        self.assertEqual(self.base, original)
        self.assertIs(confirmed[self.i], self.impulse)
        self.assertNotIn(self.i, retest)
        self.assertNotIn(self.i+1, self.base)
        p = retest[self.i+1]
        f, x = self.study.f, self.study.idx[self.i+1]
        self.assertEqual((p.period, p.side, p.level), (1, 1, self.impulse.level))
        self.assertEqual(p.atr, f.atr[x])
        self.assertNotEqual(p.atr, self.impulse.atr)
        self.assertEqual(p.stop, min(f.c[x]-1.2*f.atr[x], f.swing[0][x]-.25*f.atr[x]))
        self.assertTrue({DECISION, DECISION+60} <= strong)
        self.assertTrue(self.hot <= hot)
        self.assertIn(DECISION+60, hot)
        self.assertNotIn(DECISION, hot)
        self.assertTrue(all(type(t) is int for t in strong | hot))

    def test_m30_filter_and_retest_are_independent(self):
        x = self.study.idx[self.i]
        for direction in (-1, 0):
            self.study.model.body[30][x] = direction
            confirmed, retest, strong, _ = classify(self.study, self.base)
            self.assertNotIn(self.i, confirmed)
            self.assertNotIn(DECISION, strong)
            self.assertIn(self.i+1, retest)

    def test_nonbuy_priority_and_no_reinstatement_of_filtered_impulses(self):
        for side, period in ((-1, 1), (1, 100), (-1, 0)):
            protected = replace(self.impulse, side=side, period=period)
            base = {self.i: self.impulse, self.i+1: protected}
            confirmed, retest, strong, _ = classify(self.study, base)
            self.assertIs(confirmed[self.i+1], protected)
            self.assertIs(retest[self.i+1], protected)
            if side == -1:
                self.assertNotIn(DECISION+60, strong)
        filtered = {i: p for i, p in self.base.items() if p.side < 0 or p.period != 1}
        self.assertEqual(classify(self.study, filtered)[:2], (filtered, filtered))

    def test_retest_requires_direction_hold_and_valid_range(self):
        x, f = self.study.idx[self.i+1], self.study.f
        edge = self.impulse.level
        for values, pos, invalid in (
            (f.trend, x-1, -1), (f.trend, x, 0), (f.o, x, f.c[x]),
            (f.c, x, edge), (f.hi, x, edge+4.), (f.hi, x, float("nan")),
            (f.lo, x, edge-.35*f.atr[x]-.01),
            (f.m["time"], self.i+1, DECISION+120),
        ):
            previous = values[pos]
            values[pos] = invalid
            self.assertFalse(classify(self.study, {self.i: self.impulse})[1])
            values[pos] = previous
        f.lo[x] = edge-.35*f.atr[x]
        self.assertIn(self.i+1, classify(self.study, {self.i: self.impulse})[1])

    def test_retest_expires_at_session_close(self):
        end = int(self.study.f.m["time"].searchsorted(MONDAY+19*3600))
        self.assertIn(end-1, self.study.idx)
        self.assertNotIn(end, self.study.idx)
        self.assertFalse(classify(self.study, {end-1: self.impulse})[1])

    def test_strong_short_requires_all_closed_bodies_and_half_atr(self):
        f, x = self.study.f, self.study.idx[self.i]
        f.trend[x] = -1
        for n in (5, 15, 30):
            self.study.model.body[n][x] = -1
        f.o[x] = f.c[x]
        f.c[x] = f.o[x]-.5*f.atr[x]
        sell = {self.i: replace(self.impulse, side=-1)}
        self.assertEqual(classify(self.study, sell)[2], {DECISION})
        for n in (5, 15, 30):
            self.study.model.body[n][x] = 0
            self.assertFalse(classify(self.study, sell)[2])
            self.study.model.body[n][x] = -1
        f.c[x] += .01
        self.assertFalse(classify(self.study, sell)[2])

    def test_unfinished_and_later_candles_cannot_change_earlier_plans(self):
        original = classify(self.study, self.base)
        for cutoff in (DECISION, DECISION+60, MONDAY+DAY+14*3600+13*60):
            raw = self.raw.copy()
            k = raw["time"].searchsorted(cutoff)
            raw["high"][k] += 25.
            raw["close"][k] = raw["high"][k]
            for field in ("open", "close", "high", "low"):
                raw[field][k+1:] += 150.
            other, changed, _ = study(raw)
            alternate = classify(other, changed)
            end = self.study.f.m["time"].searchsorted(cutoff, side="right")
            for a, b in zip(original[:2], alternate[:2]):
                self.assertEqual({i: p for i, p in a.items() if i < end},
                                 {i: p for i, p in b.items() if i < end})
            for a, b in zip(original[2:], alternate[2:]):
                self.assertEqual({t for t in a if t <= cutoff}, {t for t in b if t <= cutoff})


if __name__ == "__main__":
    unittest.main()
