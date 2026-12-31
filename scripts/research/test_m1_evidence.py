"""Independent checks of the ten M1 trials on the development prefix only."""
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_evidence import DEC, TRIALS, Research, development, load_inputs
from m1_setups import Setup
from test_m1_activity import poison_unclosed


def additional_setups(bars):
    """Reconstruct both round 9 additions in integer cents, outside the feature engine."""
    m = bars["M1"]
    times = m["time"].tolist()
    index = {t: i for i, t in enumerate(times)}
    o, hi, lo, c = (np.rint(m[k] * 100).astype(int).tolist()
                    for k in ("open", "high", "low", "close"))

    def atr(end):
        # 'end' is inclusive. True range can include a gap from the prior close.
        total = sum(max(hi[j] - lo[j], abs(hi[j] - c[j-1]), abs(lo[j] - c[j-1]))
                    for j in range(end - 13, end + 1))
        return round(total / 1400, 8)

    def body(t, seconds):
        end = t - t % seconds
        return c[index[end - 60]] - o[index[end - seconds]]

    pre, now, setups = {}, {}, {}
    for i, t in enumerate(times):
        if not 9 * 3600 <= t % 86400 < 19 * 3600:
            continue
        pre[i], now[i] = atr(i - 7), atr(i - 1)
        width = hi[i-1] - lo[i-1]
        if not 0 < width / 100 <= 2.5 * now[i]:
            continue
        # The sign of SMA100 minus SMA200 is the sign of the difference
        # between the latest 100 closes and the preceding disjoint 100.
        diff = sum(c[i-100:i]) - sum(c[i-200:i-100])
        if diff == 0:
            continue
        side = 1 if diff > 0 else -1
        if side * (c[i-2] - o[i-2]) >= 0 or side * (c[i-1] - o[i-1]) <= 0:
            continue
        if t % 86400 < 14 * 3600:
            if now[i] < 2 or any(side * body(t, n * 60) >= 0 for n in (15, 30)):
                continue
            level = min(lo[i-17:i-2]) if side == 1 else max(hi[i-17:i-2])
            if side * (c[i-2] - level) >= 0 or side * (c[i-1] - level) <= 0:
                continue
        else:
            if now[i] + 1e-9 < c[i-1] / 200000:
                continue
            level = c[i-7]
            shock = side * (level - c[i-2])
            recovered = side * (c[i-1] - c[i-2])
            if shock / 100 + 1e-9 < 2.5 * pre[i] or 4 * recovered < shock:
                continue

        price, vol = c[i-1] / 100, now[i]
        swing = (min(lo[i-5:i]) if side == 1 else max(hi[i-5:i])) / 100
        stop = (min if side == 1 else max)(price - side * 1.2 * vol, swing - side * .25 * vol)
        horizons = [m[i-61:i-1]]
        for key, seconds, count in (("H1", 3600, 6), ("D1", 86400, 1)):
            rows = bars[key]
            end = rows["time"].searchsorted(t - seconds, side="right")
            horizons.append(rows[end-count:end])
        levels = [float(max(g["high"]) if side == 1 else min(g["low"])) for g in horizons]
        obstacle = min((v for v in levels if side * (v - price) > 0),
                       key=lambda v: abs(v - price), default=0.)
        setups[i] = Setup(side, vol, stop, obstacle, level / 100)
    return pre, now, setups


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            model = development(load_inputs()[0])
        except FileNotFoundError as exc:
            raise unittest.SkipTest(f"Private M1 archive unavailable: {exc.filename}") from exc
        cls.engine = Research(model)
        cls.bars = model.feat.bars
        cls.times = cls.bars["M1"]["time"]
        cls.base = model.plans(19)
        cls.plans = {n: cls.engine.plans(n) for n in TRIALS}
        cls.pre, cls.now, cls.extras = additional_setups(cls.bars)

    def test_initial_and_confirmation_atr(self):
        self.assertTrue(all(int(r["time"][-1]) < DEC for r in self.bars.values()))
        self.assertEqual(len(self.pre), 36600)
        np.testing.assert_array_equal(self.engine.f.i, list(self.pre))
        np.testing.assert_array_equal(self.engine.before, list(self.pre.values()))
        np.testing.assert_array_equal(self.engine.f.atr, list(self.now.values()))

    def test_selected_signals_on_every_development_minute(self):
        expected = self.extras | self.base
        self.assertEqual(self.plans[9], expected)
        counts = Counter((self.times[i] % 86400 < 14 * 3600, p.side)
                         for i, p in expected.items() if i not in self.base)
        self.assertEqual(counts, {(True, 1): 8, (True, -1): 13, (False, 1): 22, (False, -1): 55})

    def test_every_round_preserves_original_signal_priority(self):
        self.assertEqual(set(self.plans), set(range(1, 11)))
        for n, plans in self.plans.items():
            with self.subTest(trial=n):
                self.assertEqual({i: plans.get(i) for i in self.base}, self.base)
                self.assertTrue(plans.keys() - self.base.keys())

    def test_all_decisions_to_each_cutoff_ignore_unclosed_prices(self):
        indices = list(self.pre)
        # Session boundaries, H4 close and both sides of the 14:00 transition.
        cutoffs = {next(i for i in indices if self.times[i] % 86400 == minute * 60)
                   for minute in (540, 719, 720, 839, 840, 841, 1139)}
        for plans in self.plans.values():
            added = sorted(plans.keys() - self.base.keys())
            cutoffs.add(added[len(added) // 2])
        for i in sorted(cutoffs):
            changed = Research(development(poison_unclosed(self.bars, int(self.times[i]))))
            for n, plans in self.plans.items():
                with self.subTest(decision=i, trial=n):
                    self.assertEqual({j: p for j, p in changed.plans(n).items() if j <= i},
                                     {j: p for j, p in plans.items() if j <= i})


if __name__ == "__main__":
    unittest.main()
