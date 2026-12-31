"""Synthetic checks for six closed-candle M1 entry streams."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_execution_data import DAY, frames
from m1_lab import engine
from m1_pace_entries import entries
from test_m1_lab_rules import MONDAY, OPEN, synthetic


def generate(raw):
    source = engine(frames(raw, MONDAY), MONDAY+2*DAY)
    return source, entries(source)


def reflected(raw):
    copy = raw.copy()
    for name, source in (("open", "open"), ("high", "low"), ("low", "high"), ("close", "close")):
        copy[name] = 6400.-raw[source]
    return copy


class PaceEntries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = synthetic()
        cls.raw["tick_volume"] = np.arange(len(cls.raw)) % 49+1
        cls.study, cls.plans = generate(cls.raw)

    def test_all_streams_have_symmetric_sides_and_structural_stops(self):
        other, reverse = generate(reflected(self.raw))
        self.assertEqual(set(self.plans), {f"P{n:02}" for n in range(1, 7)})
        for code, signals in self.plans.items():
            self.assertTrue(signals)
            self.assertEqual(signals.keys(), reverse[code].keys())
            for i, p in signals.items():
                q = reverse[code][i]
                f, x = self.study.f, self.study.idx[i]
                self.assertTrue(9*3600 <= f.m["time"][i] % DAY < 19*3600)
                self.assertEqual((p.side, q.side), (f.trend[x], other.f.trend[x]))
                self.assertEqual((p.side, p.period, p.atr), (1, 10+int(code[1:]), f.atr[x]))
                self.assertEqual(q.side, -1)
                self.assertAlmostEqual(p.level+q.level, 6400.)
                self.assertAlmostEqual(p.stop+q.stop, 6400.)
                self.assertAlmostEqual(p.stop, min(f.c[x]-1.2*p.atr, f.swing[0][x]-.25*p.atr))
                self.assertTrue(not p.obstacle or p.obstacle > f.c[x])

    def test_volume_bands_and_ema_exclude_the_signal_bar(self):
        f, m = self.study.f, self.study.f.m
        for code, minimum in (("P01", .60), ("P02", .35), ("P06", .35)):
            for i, p in self.plans[code].items():
                x = self.study.idx[i]
                self.assertGreaterEqual(f.c[x]-f.o[x]+1e-9, minimum*p.atr)
                self.assertLessEqual(f.pc[x], p.level)
                self.assertGreater(f.c[x], p.level)
                if code == "P01":
                    history = m[i-61:i-1]
                    prices = (history["high"]+history["low"]+history["close"])/3.
                    ref = np.average(prices, weights=history["tick_volume"])
                elif code == "P02":
                    closes = m["close"][i-21:i-1]
                    ref = closes.mean()-2*closes.std()
                    self.assertLess(f.c[x], closes.mean()+2*closes.std())
                else:
                    ref = m["close"][i-101]
                    for close in m["close"][i-100:i-1]:
                        ref += (2./21.)*(close-ref)
                    for n in (5, 15):
                        self.assertEqual(self.study.model.body[n][x], p.side)
                self.assertAlmostEqual(p.level, ref)

    def test_ema_requires_both_completed_timeframes(self):
        source, plans = generate(self.raw)
        i = next(iter(plans["P06"]))
        for frame in (5, 15):
            flags = source.model.body[frame]
            x = source.idx[i]
            flags[x] = 0
            self.assertNotIn(i, entries(source)["P06"])
            flags[x] = 1

    def test_inside_bar_and_breakout_retest_use_distinct_windows(self):
        f = self.study.f
        for i, p in self.plans["P03"].items():
            mother, inside, signal = f.m[i-3:i]
            self.assertLessEqual(inside["high"], mother["high"])
            self.assertGreaterEqual(inside["low"], mother["low"])
            self.assertLessEqual(inside["high"]-inside["low"], .8*(mother["high"]-mother["low"]))
            self.assertEqual(p.level, mother["high"])
            self.assertGreater(signal["close"], p.level)
            self.assertGreaterEqual(signal["close"]-signal["open"], .45*p.atr)
        for i, p in self.plans["P04"].items():
            channel = f.m[i-14:i-2]
            breakout, retest = f.m[i-2:i]
            self.assertEqual(p.level, channel["high"].max())
            self.assertLessEqual(p.level-channel["low"].min(), 3.75*p.atr)
            self.assertGreaterEqual(breakout["close"]-breakout["open"], .5*p.atr)
            self.assertGreater(min(breakout["close"], retest["close"]), p.level)
            self.assertLessEqual(abs(retest["low"]-p.level), .30*p.atr)

    def test_hour_boundary_sweep_uses_hour_completed_before_signal_open(self):
        raw = self.raw.copy()
        k = raw["time"].searchsorted(OPEN+3600)
        edge = raw["low"][k-120:k-60].min()
        for field, delta in (("low", -.15), ("open", .01), ("close", .40), ("high", .50)):
            raw[field][k-1] = edge+delta
        source, signals = generate(raw)
        i = source.f.m["time"].searchsorted(OPEN+3600)
        self.assertEqual(signals["P05"][i].level, edge)
        raw["low"][k-1] = edge-.01
        self.assertNotIn(i, generate(raw)[1]["P05"])

    def test_prefix_and_changed_future_data_give_identical_earlier_signals(self):
        # Rebuild H1, H4 and D1 from each altered stream, including at boundaries.
        cutoffs = [OPEN+3600, MONDAY+DAY+12*3600]
        cutoffs += [self.study.f.m["time"][next(iter(p))] for p in self.plans.values()]
        for t in cutoffs:
            k = self.raw["time"].searchsorted(t)
            n = self.study.f.m["time"].searchsorted(t, side="right")
            changed = self.raw.copy()
            for field in ("open", "high", "low", "close"):
                changed[field][k:] += 175.
            changed["tick_volume"][k:] *= 7
            for stream in (self.raw[:k+1], changed):
                _, candidate = generate(stream)
                for code, plans in self.plans.items():
                    with self.subTest(time=t, code=code):
                        self.assertEqual({i: p for i, p in plans.items() if i < n},
                                         {i: p for i, p in candidate[code].items() if i < n})


if __name__ == "__main__":
    unittest.main()
