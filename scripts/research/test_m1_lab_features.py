"""Clock, continuity, look-ahead and offline parity checks for the longer study."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import label
from check_m1_history import DAY, PERIOD
from m1_execution_data import frames
from m1_history_extension import DTYPE
from m1_lab_features import Features, LabFeatures

MONDAY = label("2026-02-16")


def sample():
    days = np.arange(MONDAY - 14*DAY, MONDAY + DAY, DAY)
    days = days[(days // DAY + 3) % 7 < 5]
    t = (days[:, None] + 60 * np.arange(60, 1438)).ravel()
    m = np.zeros(len(t), dtype=DTYPE)
    x = np.arange(len(t))
    p = 3000. + x / 200 + np.sin(x / 20)
    m["time"], m["open"], m["close"] = t, p, p + .05
    m["low"], m["high"], m["spread"], m["tick_volume"] = p - .08, p + .08, 21, 1
    return frames(m, MONDAY)


def compare_features(actual, keep, expected):
    for key in "i j k d o hi lo c po ph pl pc atr hour four trend".split():
        np.testing.assert_array_equal(getattr(actual, key)[keep], getattr(expected, key))
    for a, b in zip([actual.swing, *actual.zones], [expected.swing, *expected.zones]):
        for left, right in zip(a, b):
            np.testing.assert_array_equal(left[keep], right)


class LabFeaturesTest(unittest.TestCase):
    def assert_parity(self, f, bars):
        ref = Features(bars)
        compare_features(f, ~f.early, ref)
        standard = set(ref.i)
        self.assertEqual({i: p for i, p in f.old.items() if i in standard}, ref.old)
        plans = f.build(f.trend, f.avg(f.m, f.i, 200), period=200)
        expected = ref.build(ref.trend, ref.avg(ref.m, ref.i, 200), period=200)
        self.assertEqual({i: p for i, p in plans.items() if i in standard}, expected)

    def test_clock_masks_and_original_parity(self):
        bars = sample()
        f = LabFeatures(bars)
        for mask, start, end in ((f.early, 5, 9), (f.london, 9, 14), (f.new_york, 14, 19)):
            np.testing.assert_array_equal(f.m["time"][f.i[mask]],
                                          MONDAY + np.arange(start*60, end*60) * 60)
        self.assert_parity(f, bars)

    def test_late_open_and_gap_restart_warmup(self):
        bars = sample()
        t = bars["M1"]["time"]
        late, gap = MONDAY + 165*60, MONDAY + 690*60
        bars["M1"] = bars["M1"][(t >= late) & (t != gap)]
        f = LabFeatures(bars)
        times = f.m["time"][f.i]
        self.assertEqual(times[0], late + 201*60)
        self.assertEqual(times[times > gap][0], gap + 202*60)
        self.assertEqual(f.early.sum(), 174)

    def test_missing_higher_frame_and_stale_daily(self):
        bars = sample()
        h = bars["H1"]
        bars["H1"] = h[h["time"] != MONDAY + 4*3600]
        f = LabFeatures(bars)
        self.assertEqual(f.m["time"][f.i[0]], MONDAY + 6*3600)
        d = bars["D1"]
        bars["D1"] = d[d["time"] <= MONDAY - 5*DAY]
        self.assertEqual(len(LabFeatures(bars).i), 0)

    def test_incomplete_candles_cannot_change_plan(self):
        bars = sample()
        f = LabFeatures(bars)
        for cutoff in (MONDAY + 5*3600, MONDAY + 12*3600, MONDAY + 14*3600 + 13*60):
            altered = {tf: a.copy() for tf, a in bars.items()}
            for tf, values in altered.items():
                unseen = values["time"] + PERIOD[tf] > cutoff
                for key in ("open", "high", "low", "close"):
                    values[key][unseen] += 1000.
            other = LabFeatures(altered)
            i = np.searchsorted(f.m["time"][f.i], cutoff)
            for key in "o hi lo c po ph pl pc atr hour four trend".split():
                self.assertEqual(getattr(f, key)[i], getattr(other, key)[i])
            for left, right in zip([f.swing, *f.zones], [other.swing, *other.zones]):
                self.assertEqual(tuple(a[i] for a in left), tuple(a[i] for a in right))
            self.assertEqual(f.old.get(f.i[i]), other.old.get(other.i[i]))

    def test_archived_windows_when_available(self):
        from m1_execution_data import PRIVATE, EXT_END, TICK_START, history
        from m1_execution_2025 import CACHE, history as older
        if not CACHE.exists() or not PRIVATE.exists():
            self.skipTest("Private MT5 archives unavailable")
        bars = history()[0]
        f = LabFeatures(bars)
        self.assert_parity(f, bars)
        times = f.m["time"][f.i]
        self.assertEqual(len(times), 233 * 840)
        self.assertEqual(np.sum(times < EXT_END), 231 * 840)
        self.assertEqual(np.sum(times >= TICK_START), 15 * 840)
        bars = older(np.load(CACHE, allow_pickle=False))[0].f.bars
        f = LabFeatures(bars)
        self.assert_parity(f, bars)
        self.assertEqual(len(f.i), 80 * 840)
        # Early decisions extend exposure to the 2025 Nov 28 missing H4 close.
        day = label("2025-11-28")
        idx = np.searchsorted(f.f["time"], day + 8*3600)
        self.assertEqual(np.sum((f.k > idx) & (f.k <= idx+25)), 1500)
        for key in ("low", "high"):
            four = f.f.copy()
            four["close"][idx] = bars["D1"][key][np.searchsorted(bars["D1"]["time"], day)]
            other = LabFeatures(dict(bars, H4=four))
            np.testing.assert_array_equal(f.four, other.four)
            np.testing.assert_array_equal(f.trend, other.trend)


if __name__ == "__main__":
    unittest.main()
