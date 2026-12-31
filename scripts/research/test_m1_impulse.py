"""Causal M1 impulse checks. No trading or P/L evaluation."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_activity import variants
from m1_impulse import signals
from m1_refine import DATA, DEC, Features, Refine
from m1_setups import Setup
from test_m1_activity import SECONDS, poison_unclosed
from test_m1_trials import candles


def example(pattern, clock="12:00"):
    # The first setup bar is index 199. Decision 201 is a forming candle.
    bars = candles(clock, breakout=True)
    for rows in bars.values():
        rows["time"] -= 70 * 86400
    m = bars["M1"]
    if pattern == "breakout":
        # Range 3 equals 1.5 times pre-break ATR. Body is exactly 60%.
        # Continuation clears the previous close but stays below its wick.
        m[199] = (m[199]["time"], 1000.2, 1002.5, 999.5, 1002.)
        m[200] = (m[200]["time"], 1002., 1003., 1001., 1002.25)
    else:
        # Body equals half the current ATR, with an opposite prior bar.
        m[199] = (m[199]["time"], 1000.75, 1001., 999., 1000.25)
        m[200] = (m[200]["time"], 1000.25, 1001.5, 999.5, 1001.25)
    return bars


def plans(bars):
    return signals(Refine(Features(bars)))


class ImpulseTest(unittest.TestCase):
    def test_both_directions_and_priorities(self):
        for name, buy in [
            ("breakout", Setup(1, 2.07142857, 998.4821428575, 1002.5, 1001)),
            ("momentum", Setup(1, 2., 998.5, 1003., 1001)),
        ]:
            bars = example(name)
            before = plans(bars)
            self.assertEqual({k for k, v in before.items() if 201 in v}, {name, "both", "active"})
            self.assertEqual(before[name][201], buy)
            for rows in bars.values():
                rows["open"], rows["close"] = 2000 - rows["open"], 2000 - rows["close"]
                rows["low"], rows["high"] = 2000 - rows["high"], 2000 - rows["low"]
            sell = plans(bars)[name][201]
            self.assertEqual((sell.side, sell.atr, sell.period), (-1, buy.atr, 0))
            for key in ("level", "stop", "obstacle"):
                self.assertAlmostEqual(getattr(buy, key) + getattr(sell, key), 2000.)

    def test_breakout_atr_and_range_end_before_first_setup_bar(self):
        for index, field, value, accepted in (
            (178, "high", 1005., True),     # Outside the 20-bar range
            (179, "high", 1002., False),    # Equal to edge
            (184, "low", 998., True),       # Outside the 14 true ranges
            (185, "low", 998., False),      # Enlarges pre-break ATR
            (198, "low", 998., False),
            (199, "open", 1000.21, False),  # Body under 60%
            (199, "low", 999.51, False),   # Range under 1.5 ATR
            (200, "open", 1002.25, False),  # Continuation doji
        ):
            with self.subTest(index=index, field=field):
                bars = example("breakout")
                bars["M1"][index][field] = value
                self.assertEqual(201 in plans(bars)["breakout"], accepted)
        bars = example("breakout")
        # The close immediately before the 14 TR bars still affects the first TR.
        bars["M1"][184]["close"] = bars["M1"][184]["low"] = 998.
        self.assertNotIn(201, plans(bars)["breakout"])
        bars = example("breakout")
        bars["M1"][200]["open"], bars["M1"][200]["close"] = 1001.75, 1002.
        self.assertNotIn(201, plans(bars)["breakout"])

    def test_momentum_requires_two_completed_intervals(self):
        # At 12:03 the last closed M5/M15 both end at index 197.
        bars = example("momentum", "12:03")
        m = bars["M1"]
        self.assertNotIn(201, plans(bars)["momentum"])
        m[183]["open"] = m[193]["open"] = 999.5
        self.assertIn(201, plans(bars)["momentum"])
        for first in (183, 193):
            for price in (1000., 1000.5):
                m[first]["open"] = price
                self.assertNotIn(201, plans(bars)["momentum"])
            m[first]["open"] = 999.5
        m[198]["open"] = 1001.  # Start of an incomplete bucket
        self.assertIn(201, plans(bars)["momentum"])

    def test_momentum_uses_current_atr_and_strict_wick(self):
        for index, field, value in ((199, "open", 1000.25), (200, "open", 1000.26),
                                    (200, "low", 999.4)):
            bars = example("momentum")
            bars["M1"][index][field] = value
            self.assertNotIn(201, plans(bars)["momentum"])
        bars = example("momentum")
        bars["M1"][200]["open"], bars["M1"][200]["close"] = 999.9, 1001.
        self.assertNotIn(201, plans(bars)["momentum"])

    def test_higher_trend_and_forming_price_independence(self):
        for name in ("breakout", "momentum"):
            bars = example(name)
            time = int(bars["M1"][201]["time"])
            self.assertEqual(plans(bars), plans(poison_unclosed(bars, time)))
            for tf in ("H1", "H4"):
                bars = example(name)
                bars[tf][-2]["low"] = bars[tf][-2]["close"] = 900
                self.assertNotIn(201, plans(bars)[name])


class ImpulseDevelopmentTest(unittest.TestCase):
    def test_only_development_bars_and_unchanged_history(self):
        try:
            bars = {}
            for tf in SECONDS:
                raw = np.load(DATA / (tf + ".npy"), mmap_mode="r", allow_pickle=False)
                bars[tf] = raw[:raw["time"].searchsorted(DEC)].copy()
                self.assertTrue(np.all(bars[tf]["time"] < DEC))
        except FileNotFoundError:
            self.skipTest("Private development history unavailable")
        model = Refine(Features(bars))
        actual, old = signals(model), variants(model)
        base, local = old["round19"], old["local15"]
        self.assertEqual(actual["round19"], base)
        self.assertEqual(actual["local15"], local)
        self.assertEqual(actual["both"], actual["breakout"] | actual["momentum"])
        self.assertEqual(actual["active"], actual["both"] | local)
        for key in ("breakout", "momentum", "both", "active"):
            self.assertEqual({i: actual[key][i] for i in base}, base)
        times = bars["M1"]["time"]
        for name in ("breakout", "momentum"):
            for side in (-1, 1):
                indices = sorted(i for i, p in actual[name].items() if i not in base and p.side == side)
                self.assertTrue(indices)
                cutoff = indices[len(indices) // 2]
                altered = plans(poison_unclosed(bars, int(times[cutoff])))
                for key in actual:
                    self.assertEqual({i: p for i, p in actual[key].items() if i <= cutoff},
                                     {i: p for i, p in altered[key].items() if i <= cutoff})


if __name__ == "__main__":
    unittest.main()
