"""Offline boundary and reconciliation checks for L21 entry attribution."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_entry_diagnostic as diagnostic


class EntryDiagnosticTests(unittest.TestCase):
    def setUp(self):
        m = np.zeros(76, dtype=[("time", "i8"), ("close", "f8"), ("high", "f8"), ("low", "f8")])
        m["time"] = 14*3600 + np.arange(-75, 1) * 60
        m["close"], m["high"], m["low"] = 100., 102., 98.
        m["high"][-15:-1], m["low"][-15:-1] = 101., 99.
        self.m = m
        self.trade = dict(opened=14*3600, side=1, period=1, added=True)
        self.plan = SimpleNamespace(side=1, period=1, atr=2.)

    def tags(self, spread=.13):
        return diagnostic.labels(self.trade, self.plan, self.m, 75, spread, .10, .07)

    def test_first_later_minute_and_cost_boundaries(self):
        tags = self.tags()
        self.assertEqual(tags["signal_by_band"], "breakout_later")
        self.assertEqual(tags["signal_by_position"], "breakout_add")
        self.assertEqual(tags["relative_atr"], "lower")
        self.assertEqual(tags["entry_cost_to_atr"], "20_to_40pct")
        self.assertEqual(self.tags(.12)["entry_cost_to_atr"], "below_20pct")
        self.assertEqual(self.tags(.53)["entry_cost_to_atr"], "40pct_or_more")
        self.m["time"] -= 60
        self.trade["opened"] -= 60
        self.assertEqual(self.tags()["band"], "earlier")

    def test_unseen_candle_is_ignored(self):
        original = self.tags()
        self.m["high"][-1], self.m["close"][-1] = 500., 490.
        self.assertEqual(self.tags(), original)
        self.m["high"][-2] = 150.
        with self.assertRaisesRegex(ValueError, "ATR mismatch"):
            self.tags()

    def test_reconciliation_rejects_wrong_totals(self):
        tagged = [(self.tags(), 1.5, .49), (self.tags(), -1., .49)]
        ref = dict(closed=2, wins=1, net_usd=.50, costs_usd=.98)
        result = diagnostic.breakdown(tagged, ref)
        self.assertEqual(result["position", "add"]["net_usd"], .50)
        self.assertEqual(result["position", "fresh"]["trades"], 0)
        with self.assertRaises(AssertionError):
            diagnostic.breakdown(tagged, dict(ref, costs_usd=0))


if __name__ == "__main__":
    unittest.main()
