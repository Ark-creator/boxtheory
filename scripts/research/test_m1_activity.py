"""Offline checks of priority and information timing for the M1 activity variants."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from capture_m1_swing import DATA
from m1_activity import variants
from m1_refine import Refine
from m1_setups import Setup
from m1_trials import DEC, Features


SECONDS = {"M1": 60, "H1": 3600, "H4": 14400, "D1": 86400}


def poison_unclosed(bars, decision):
    """Retain all closed bars, including bars that closed exactly at decision."""
    result = {}
    for frame, width in SECONDS.items():
        rows = result[frame] = bars[frame].copy()
        # Each timestamp is the open. This includes the current decision M1
        # candle and the already started but incomplete higher candles.
        tail = rows[rows["time"].searchsorted(decision - width, side="right"):]
        seq = np.arange(len(tail))
        mid = 10000. + width + seq % 97
        direction = np.where(seq % 2, 1., -1.)
        tail["open"] = mid + 30. * direction
        tail["close"] = mid - 30. * direction
        tail["high"] = mid + 50.
        tail["low"] = mid - 50.
    return result


class ActivityHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bars = {}
        try:
            for frame in SECONDS:
                raw = np.load(DATA / (frame + ".npy"), mmap_mode="r", allow_pickle=False)
                cls.bars[frame] = raw[:raw["time"].searchsorted(DEC)].copy()
                cls.bars[frame].setflags(write=False)
        except FileNotFoundError as exc:
            raise unittest.SkipTest(f"Private M1 history unavailable: {exc.filename}") from exc
        model = Refine(Features(cls.bars))
        cls.feat = model.feat
        cls.eligible = set(map(int, model.feat.i))
        cls.times = cls.bars["M1"]["time"]
        cls.baseline = model.plans(19).copy()
        cls.plans = variants(model)

    def test_preserve_round19_priority_and_add_signals(self):
        self.assertTrue(self.baseline)
        self.assertEqual(self.plans["round19"], self.baseline)
        self.assertGreater(len(self.plans), 1)
        for name, plans in self.plans.items():
            with self.subTest(variant=name):
                self.assertEqual({i: plans.get(i) for i in self.baseline}, self.baseline)
                self.assertTrue(plans.keys() <= self.eligible)
                if name != "round19":
                    self.assertTrue(plans.keys() - self.baseline.keys())
                for plan in plans.values():
                    self.assertIsInstance(plan, Setup)
                    self.assertIn(plan.side, (-1, 1))

    def test_rejection_reference_precedes_both_setup_minutes(self):
        # Reconstruct levels from broker timestamps, including decisions at
        # :00 and :01 where the most recent M5 overlaps the two-bar pattern.
        feat = self.feat
        m = self.bars["M1"]
        index = {int(t): i for i, t in enumerate(self.times)}
        expected = {}
        for x, i in enumerate(feat.i):
            side = int(feat.trend[x])
            if i in self.baseline or not side or feat.atr[x] < 2:
                continue
            start = int(self.times[i]) - 120
            stop = start // 300 * 300
            prior = [index[t] for t in range(stop - 300, stop, 60)]
            level = min(m["low"][prior]) if side > 0 else max(m["high"][prior])
            a, b = m[i - 2], m[i - 1]
            if not (0 < b["high"] - b["low"] <= 2.5 * feat.atr[x]):
                continue
            if side > 0:
                valid = (a["low"] < level < a["close"] and a["open"] < a["close"]
                         and b["close"] > max(b["open"], a["high"]))
            else:
                valid = (a["high"] > level > a["close"] and a["open"] > a["close"]
                         and b["close"] < min(b["open"], a["low"]))
            if valid:
                expected[int(i)] = (side, float(level))
        actual = {i: (p.side, p.level) for i, p in self.plans["reject5"].items() if i not in self.baseline}
        self.assertEqual(actual, expected)

    def test_decisions_ignore_forming_and_future_prices(self):
        # Exercise session edges, M5/M15/M30 boundaries and an H4 rollover.
        # Test holds too, as a leaked future price could introduce a signal.
        indices = sorted(self.eligible)
        samples = set()
        for minute in (540, 665, 675, 690, 719, 720, 721, 1139):
            matches = [i for i in indices if self.times[i] % 86400 == minute * 60]
            self.assertTrue(matches)
            samples.add(matches[len(matches) // 2])
        # Sample each available side for the baseline and each variant's
        # additional setups. Prefer a boundary entry when one is available.
        for name, plans in self.plans.items():
            pool = sorted(plans if name == "round19" else plans.keys() - self.baseline.keys())
            self.assertTrue(pool, name)
            for side in (-1, 1):
                hits = [i for i in pool if plans[i].side == side]
                if hits:
                    aligned = [i for i in hits if self.times[i] % 900 == 0]
                    choices = aligned or hits
                    samples.add(choices[len(choices) // 2])
        for i in sorted(samples):
            stamp = int(self.times[i])
            self.assertLess(stamp, DEC)
            changed = variants(Refine(Features(poison_unclosed(self.bars, stamp))))
            self.assertEqual(changed.keys(), self.plans.keys())
            for name, plans in self.plans.items():
                with self.subTest(variant=name, decision=stamp):
                    self.assertEqual(changed[name].get(i), plans.get(i))
                    # A global normalization could also change earlier signals.
                    self.assertEqual({k: p for k, p in changed[name].items() if k < i},
                                     {k: p for k, p in plans.items() if k < i})


if __name__ == "__main__":
    unittest.main()
