"""Synthetic causal and boundary tests for the ten M1 confirmation trials."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_trials import Features
from test_m1_setups import example


def candles(clock="12:00", breakout=False, mirror=False):
    # Two consecutive decisions. Row 199 is the setup, 200 the confirmation
    # and 201 the still-forming execution candle. H1/H4 trend is initially up.
    bars = example("2026-12-15T" + clock)
    m = bars["M1"] = np.concatenate([bars["M1"][:1], bars["M1"]])
    m["time"][0] -= 60
    width = 1.0 if breakout else .75
    m["open"] = m["close"] = 1000
    m["low"], m["high"] = 1000 - width, 1000 + width
    if breakout:
        m[199] = (m["time"][199], 1000.1, 1001.9, 999.9, 1001.6)
        m[200] = (m["time"][200], 1001.6, 1001.8, 999.8, 1000.7)
    else:
        m[198]["close"] = 1000.4
        m[199] = (m["time"][199], 1000.1, 1000.8, 999.8, 1000.7)
        m[200] = (m["time"][200], 1000.7, 1001.2, 1000.6, 1001.0)
    if mirror:
        for rows in bars.values():
            rows["open"], rows["close"] = 2000 - rows["open"], 2000 - rows["close"]
            rows["low"], rows["high"] = 2000 - rows["high"], 2000 - rows["low"]
    return bars


class ConfirmationTrialsTest(unittest.TestCase):
    def test_quiet_requires_a_later_close_through_the_first_wick(self):
        bars = candles()
        feat = Features(bars)
        self.assertIn(200, feat.old)
        self.assertNotIn(200, feat.signals(10))
        trade = feat.signals(10)[201]
        self.assertEqual((trade.side, trade.period, trade.atr, trade.level), (1, 200, 1.4, 1000.0055))
        self.assertAlmostEqual(trade.stop, 998.90)
        self.assertEqual(trade.obstacle, 1003)
        bars["M1"][200]["close"] = bars["M1"][199]["high"]
        self.assertNotIn(201, Features(bars).signals(10))

    def test_breakout_uses_prior_30_and_a_close_back_inside(self):
        bars = candles("14:00", True)
        bars["M1"][168]["high"] = 1008  # Outside the preceding 30 completed bars.
        trade = Features(bars).signals(10)[201]
        self.assertEqual((trade.side, trade.period, trade.atr, trade.level), (-1, 0, 2.0, 1001))
        self.assertAlmostEqual(trade.stop, 1003.1)
        self.assertEqual(trade.obstacle, 999)
        bars["M1"][169]["high"] = 1008  # Inside that range, so there is no break.
        self.assertNotIn(201, Features(bars).signals(10))
        bars = candles("14:00", True)
        bars["M1"][200]["close"] = 1001  # Equal is not a close back inside.
        self.assertNotIn(201, Features(bars).signals(10))

    def test_strong_and_quiet_branches_are_symmetric(self):
        for high in (False, True):
            a, b = (Features(candles("14:00", high, mirror)).signals(10)[201] for mirror in (False, True))
            self.assertEqual((a.side, a.period, a.atr), (-b.side, b.period, b.atr))
            for key in ("stop", "level", "obstacle"):
                self.assertAlmostEqual(getattr(a, key) + getattr(b, key), 2000)

    def test_regime_boundaries_use_confirmed_atr_and_actual_decision_clock(self):
        for high, clock, expected in [(True, "13:59", False), (True, "14:00", True),
                                      (True, "18:59", True), (True, "19:00", False),
                                      (False, "09:00", False), (False, "09:01", True)]:
            with self.subTest(high=high, clock=clock):
                self.assertEqual(201 in Features(candles(clock, high)).signals(10), expected)
        bars = candles("14:00", True)
        bars["M1"][200]["low"] += .1
        feat = Features(bars)
        self.assertIn(201, feat.signals(4))
        self.assertNotIn(201, feat.signals(10))

    def test_horizontal_alone_is_dropped_only_from_final_quiet_branch(self):
        bars = candles()
        bars["M1"][199]["low"] = 999.15
        feat = Features(bars)
        self.assertEqual(feat.signals(9)[201].period, 0)
        self.assertNotIn(201, feat.signals(10))

    def test_new_closed_higher_bar_can_veto_prior_setup(self):
        for tf in ("H1", "H4"):
            bars = candles("12:00")
            row = bars[tf][-2]
            row["low"] = row["close"] = 900
            feat = Features(bars)
            self.assertEqual(feat.old[200].side, 1)
            self.assertNotIn(201, feat.signals(10))

    def test_forming_or_future_prices_do_not_affect_any_trial(self):
        for high in (False, True):
            bars = candles("16:00", high)
            reference = Features(bars)
            for tf, rows in list(bars.items()):
                rows[-1] = (rows[-1]["time"], 200, 3000, 1, 10)
                later = rows[-1:].copy()
                later["time"] += {"M1": 60, "H1": 3600, "H4": 14400, "D1": 86400}[tf]
                bars[tf] = np.concatenate([rows, later])
            poisoned = Features(bars)
            for trial in range(11):
                with self.subTest(high=high, trial=trial):
                    self.assertEqual(reference.signals(trial),
                                     {i: v for i, v in poisoned.signals(trial).items() if i <= 201})


if __name__ == "__main__":
    unittest.main()
