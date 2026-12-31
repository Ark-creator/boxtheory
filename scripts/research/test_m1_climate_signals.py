"""Causal regime and signal checks on synthetic M1 bars with higher-frame history."""
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_short
from m1_climate_signals import _classify, _ema25, features, PULLBACK, SWEEP
from m1_execution_data import DAY, frames
from m1_lab import engine
from m1_setups import Setup
from test_m1_lab_rules import MONDAY, OPEN, synthetic


AT = OPEN + 70*60


def build(raw):
    return engine(frames(raw, MONDAY), MONDAY + 2*DAY)


def fixture(kind, side):
    """Mirror only the local test prices and higher-frame direction flags."""
    raw = synthetic()
    k = int(raw["time"].searchsorted(AT))
    anchor = float(raw["open"][k])
    if kind == "sweep":
        c = np.tile([-.15, .15], 40)
        o, h, lo = np.zeros(80), np.full(80, .5), np.full(80, -.5)
        o[-1], h[-1], lo[-1], c[-1] = 0., .45, -.8, .35
    else:
        c = np.arange(-79., 1.) * .10
        o, h, lo = c - .03, c + .5, c - .5
        o[-2], h[-2], lo[-2], c[-2] = -.2, -.1, -1.7, -1.6
        o[-1], h[-1], lo[-1], c[-1] = -1.6, .2, -1.7, .1
    for key, offsets in (("open", o), ("high", h if side==1 else lo),
                         ("low", lo if side==1 else h), ("close", c)):
        raw[key][k-80:k] = anchor + side*offsets
    st = build(raw)
    i = int(st.f.m["time"].searchsorted(AT))
    x = st.idx[i]
    st.f.trend[x] = side
    for n in (5, 15, 30):
        st.model.body[n][x] = side
    return st, i, x, anchor


def actual(raw):
    st = build(raw)
    inputs = m1_short.old.inputs(st)[0]["L21"]
    _, base, _, _, _ = m1_short.features(st, {"L21": inputs})["L21"]
    return st, features(st, base)


class MarketContext(unittest.TestCase):
    def test_no_overlap_between_atr_and_its_reference(self):
        st, i, x, anchor = fixture("sweep", 1)
        f = st.f
        f.m["high"][i-74] = anchor+1.5
        f.m["high"][i-75] = f.m["high"][i-14] = anchor+100.
        self.assertAlmostEqual(_classify(f)[1][x], f.atr[x] / (61./60))
        f.m["time"][i-75] -= 60
        with self.assertRaises(ValueError):
            _classify(f)

    def test_extreme_boundaries_and_removal(self):
        st, i, x, _ = fixture("sweep", 1)
        base = {i: Setup(1, 1., period=100)}
        f = st.f
        for atr, width in ((1.8, 1.), (1., 2.4), (0., 1.)):
            f.atr[x], f.hi[x] = atr, f.lo[x]+width
            g, a, info, strong = features(st, base)
            self.assertEqual(info[AT].regime, "extreme")
            self.assertTrue(i not in g and i not in a and AT not in strong)
        f.atr[x], f.hi[x] = 1.79, f.lo[x]+1.5
        self.assertIn(i, features(st, base)[0])

    def test_efficiency_thresholds_and_unaligned_trend(self):
        st, i, x, anchor = fixture("sweep", 1)
        f = st.f
        for e, trend, expected in ((.15, 1, "range"), (.16, 1, "neutral"),
                                   (.20, 1, "trend"), (.21, 0, "neutral")):
            f.trend[x] = trend
            steps = np.tile([1.+e, -1.+e], 15)*.03
            f.m["close"][i-31:i] = anchor+np.r_[0., np.cumsum(steps)]
            self.assertEqual(_classify(f)[0][x], expected)
        base = {i:Setup(-1, 1., period=1)}
        g, a, _, _ = features(st, base)
        self.assertIs(g[i], base[i])
        self.assertIs(a[i], base[i])

    def test_sweep_replaces_range_and_rejects_two_sided_or_countertrend(self):
        for side in (1, -1):
            st, i, x, price = fixture("sweep", side)
            base = {i: Setup(-side, 1., period=1)}
            g, a, info, strong = features(st, base)
            self.assertIs(g[i], base[i])
            self.assertEqual((info[AT].kind, info[AT].regime), ("sweep", "range"))
            self.assertEqual((a[i].period, a[i].side, a[i].level), (SWEEP, side, price-side*.5))
            self.assertEqual(a[i].atr, info[AT].atr)
            self.assertGreater(side*(st.f.c[x]-a[i].stop), 0.)
            self.assertNotIn(AT, strong)
            st.f.trend[x] = -side
            self.assertNotIn(i, features(st, base)[1])
            st.f.trend[x] = 0
            self.assertIn(i, features(st, base)[1])
            if side == 1:
                st.f.hi[x] = price+.8
            else:
                st.f.lo[x] = price-.8
            self.assertNotIn(i, features(st, base)[1])

    def test_trend_addition_alignment_and_original_precedence(self):
        for side in (1, -1):
            st, i, x, _ = fixture("pullback", side)
            g, a, info, strong = features(st, {})
            self.assertFalse(g)
            self.assertEqual((info[AT].kind, info[AT].regime), ("pullback", "trend"))
            self.assertEqual((a[i].period, a[i].side), (PULLBACK, side))
            self.assertIn(AT, strong)
            base = {i: Setup(-side, 1., period=0)}
            g, a, info, strong = features(st, base)
            self.assertIs(a[i], base[i])
            self.assertNotIn(AT, strong)
            self.assertEqual(info[AT].kind, "original")
            st.model.body[30][x] = 0
            _, a, _, strong = features(st, {})
            self.assertIn(i, a)
            self.assertNotIn(AT, strong)
            for n in (5, 15):
                st.model.body[n][x] = -side
                self.assertNotIn(i, features(st, {})[1])
                st.model.body[n][x] = side

    def test_ema_resets_at_day_boundary(self):
        raw = synthetic()
        k = int(raw["time"].searchsorted(MONDAY))
        ema = _ema25(raw)
        self.assertTrue(np.isnan(ema[k:k+24]).all())
        seed = raw["close"][k:k+25].mean()
        self.assertAlmostEqual(ema[k+24], seed)
        self.assertAlmostEqual(ema[k+25], (12.*seed+raw["close"][k+25])/13.)

    def test_no_influence_from_current_or_future_candles(self):
        raw = synthetic()
        st, (g, a, info, strong) = actual(raw)
        t = st.f.m["time"]
        self.assertTrue(g and a)
        self.assertEqual(set(info), {int(t[i]) for i in g.keys() | a.keys()} |
                         {k for k,c in info.items() if c.regime == "extreme"})
        cutoffs = [OPEN+31*60, MONDAY+DAY+12*3600, MONDAY+DAY+14*3600+7*60,
                   t[min(g)], t[max(a)]]
        for cutoff in cutoffs:
            k = raw["time"].searchsorted(cutoff)
            changed = raw.copy()
            for key in ("open", "high", "low", "close"):
                changed[key][k:] += 150.
            for other in (changed, raw[:k+1]):
                _, (g2, a2, info2, strong2) = actual(other)
                for one, two in ((g, g2), (a, a2)):
                    self.assertEqual({i:p for i,p in one.items() if t[i]<=cutoff},
                                     {i:p for i,p in two.items() if t[i]<=cutoff})
                self.assertEqual({d:v for d,v in info.items() if d<=cutoff},
                                 {d:v for d,v in info2.items() if d<=cutoff})
                self.assertEqual({d for d in strong if d<=cutoff},
                                 {d for d in strong2 if d<=cutoff})


if __name__ == "__main__":
    unittest.main()
