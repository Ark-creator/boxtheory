"""Synthetic delay, collision, reversal and prefix checks for M1 confirmations."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import m1_short
from m1_execution_data import DAY, frames
from m1_lab import engine
from m1_ratchet_entries import streams
from m1_setups import Setup
from test_m1_lab_rules import MONDAY, OPEN, synthetic


AT = OPEN+70*60
SIGNAL = (0., .75, -.10, .60)
CONFIRM = (.40, 1., .30, .90)
QUIET = (.40, .70, .35, .40)


def sample(after, side=1, when=AT, period=100):
    raw = synthetic()
    k = raw["time"].searchsorted(when)
    anchor = raw["open"][k]
    for j, (o, h, lo, c) in enumerate([SIGNAL, *after], k-1):
        raw["open"][j], raw["close"][j] = anchor+side*o, anchor+side*c
        raw["high"][j] = anchor+max(side*h, side*lo)
        raw["low"][j] = anchor+min(side*h, side*lo)
    study = engine(frames(raw, MONDAY), MONDAY+2*DAY)
    i = int(study.f.m["time"].searchsorted(when))
    return study, i, Setup(side, 1., anchor-side*.80, level=anchor+side*.40, period=period)


def actual(raw):
    st = engine(frames(raw, MONDAY), MONDAY+2*DAY)
    selected = m1_short.old.inputs(st)[0]["L21"]
    base = m1_short.features(st, {"L21": selected})["L21"][1]
    return st, streams(st, base)


class Confirmations(unittest.TestCase):
    def test_one_bar_continuation_and_countertrend_reversal_rebuild(self):
        for side, period in ((1, 100), (-1, 0)):
            st, i, p = sample([CONFIRM], side=side, period=period)
            base = {i: p}
            out = streams(st, base)
            self.assertIs(out["E0"], base)
            self.assertEqual(base, {i: p})
            self.assertIs(out["E4"][i], p)
            self.assertEqual(out["E1"], out["E2"])
            q = out["E1"][i+1]
            f, y = st.f, st.idx[i+1]
            self.assertEqual((q.side, q.period, q.level, q.atr), (side, period, p.level, f.atr[y]))
            self.assertEqual(f.trend[y], 1)
            stop = (min(f.c[y]-1.2*q.atr, f.swing[0][y]-.25*q.atr) if side == 1 else
                    max(f.c[y]+1.2*q.atr, f.swing[1][y]+.25*q.atr))
            self.assertEqual(q.stop, stop)
            st.f.trend[y] = -1
            self.assertFalse(streams(st, base)["E1"])

    def test_midpoint_waits_three_bars_and_cancels_on_stop_touch(self):
        for side in (1, -1):
            for delay in range(1, 5):
                st, i, p = sample([QUIET]*(delay-1)+[CONFIRM], side=side)
                out = streams(st, {i: p})
                self.assertEqual(set(out["E2"]), {i+delay} if delay <= 3 else set())
                self.assertEqual(bool(out["E1"]), delay == 1)
            st, i, p = sample([(.40, .60, -.80, .40), CONFIRM], side=side)
            self.assertFalse(streams(st, {i: p})["E2"])
            st, i, p = sample([CONFIRM], side=side)
            touch = st.f.lo[st.idx[i+1]] if side == 1 else st.f.hi[st.idx[i+1]]
            self.assertFalse(streams(st, {i: replace(p, stop=touch)})["E2"])

    def test_midpoint_uses_initial_atr_and_deterministic_collision_order(self):
        st, i, p = sample([(.60, 1., .55, .85)])
        self.assertIn(i+1, streams(st, {i: p})["E2"])
        self.assertNotIn(i+1, streams(st, {i: replace(p, atr=.99)})["E2"])
        st, i, p = sample([QUIET, CONFIRM, CONFIRM])
        later = replace(p, period=200)
        for base in ({i: p, i+1: later}, {i+1: later, i: p}):
            result = streams(st, base)["E2"]
            self.assertEqual(list(result), [i+2])
            self.assertEqual(result[i+2].period, 100)

    def test_sell_retest_uses_new_atr_and_preserves_immediate_priority(self):
        st, i, p = sample([CONFIRM], side=-1, period=1)
        f, x, y = st.f, st.idx[i], st.idx[i+1]
        f.trend[x] = f.trend[y] = -1
        p = replace(p, atr=.10)
        q = streams(st, {i: p})["E3"][i+1]
        self.assertEqual((q.period, q.side, q.atr), (1, -1, f.atr[y]))
        for other in (replace(p, period=0), replace(p, side=1)):
            self.assertEqual(streams(st, {i: p, i+1: other})["E3"], {i+1: other})
        f.hi[y] = p.level+.35*f.atr[y]+.01
        self.assertFalse(streams(st, {i: p})["E3"])

    def test_outer_quarter_and_body_include_boundaries(self):
        st, i, p = sample([QUIET])
        f, x = st.f, st.idx[i]
        f.lo[x], f.hi[x] = f.c[x]-.75, f.c[x]+.25
        self.assertIn(i, streams(st, {i: replace(p, atr=1.5)})["E4"])
        self.assertFalse(streams(st, {i: replace(p, atr=1.51)})["E4"])
        f.hi[x] += .01
        self.assertFalse(streams(st, {i: p})["E4"])

    def test_expiry_at_close_and_gaps(self):
        for when in (MONDAY+19*3600-60, AT):
            st, i, p = sample([CONFIRM], when=when)
            if when == AT:
                st.f.m["time"][i+1] += 60
            out = streams(st, {i: p})
            self.assertFalse(out["E1"] or out["E2"])

    def test_truncation_and_replaced_future_never_change_earlier_decisions(self):
        raw = synthetic()
        st, original = actual(raw)
        self.assertTrue(original["E0"])
        cutoffs = [OPEN+31*60, MONDAY+DAY+12*3600, MONDAY+DAY+16*3600+7*60]
        cutoffs += [st.f.m["time"][i] for i in list(sorted(original["E0"]))[:3]]
        for t in cutoffs:
            k = raw["time"].searchsorted(t)
            end = st.f.m["time"].searchsorted(t, side="right")
            changed = raw.copy()
            for field in ("open", "high", "low", "close"):
                changed[field][k:] += 175.
            for alternative in (raw[:k+1], changed):
                _, results = actual(alternative)
                for code, plans in original.items():
                    self.assertEqual({i: p for i, p in plans.items() if i < end},
                                     {i: p for i, p in results[code].items() if i < end})


if __name__ == "__main__":
    unittest.main()
