"""Synthetic checks for the offline S06 market filters and dispatch policies."""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_dispatch_rules import DispatchBook, gates
from m1_short_rules import BY_CODE, ShortBook
from test_m1_adds_rules import CASES, OPEN, clock, plan, step


I = 80
ALL = {"S06"} | {f"F{n:02}" for n in range(1, 11)}
POLICIES = ("E0", "E1", "E2", "E3", "E4")


def bars(side=1):
    m = np.zeros(I+5, dtype=[("time", "i8"), ("open", "f8"), ("high", "f8"),
                              ("low", "f8"), ("close", "f8"), ("tick_volume", "i8")])
    m["time"] = OPEN + 60*(np.arange(len(m))-I)
    m["open"] = m["close"] = 100.+side*.05*(np.arange(len(m))-I)
    m["high"], m["low"] = m["close"]+1., m["close"]-1.
    m["tick_volume"] = 100
    return m


class ClosedBars(unittest.TestCase):
    def test_both_sides_ignore_open_and_future_bars_and_distant_history(self):
        for side in (1, -1):
            m, signal = bars(side), plan(side=side)
            self.assertEqual(gates(m, I, signal, side), ALL)
            for field in ("open", "high", "low", "close", "tick_volume"):
                m[field][I:] = 0 if field in ("low", "tick_volume") else 2000
                m[field][:I-75] = 5000
            self.assertEqual(gates(m, I, signal, side), ALL)
            for wrong in (0, -side):
                self.assertEqual(gates(m, I, signal, wrong), ALL-{"F06"})

    def test_gap_warmup_and_broker_day_boundary(self):
        for scenario in ("gap", "warmup", "midnight"):
            m = bars()
            if scenario == "gap":
                m["time"][:I-10] -= 60
            elif scenario == "midnight":
                m["time"] -= 8*3600
            with self.assertRaises(ValueError):
                gates(m, 74 if scenario == "warmup" else I, plan(), 1)

    def test_friction_and_path_efficiency_thresholds(self):
        m = bars()
        self.assertEqual(gates(m, I, replace(plan(), atr=1.96), 1), ALL)
        self.assertEqual(gates(m, I, replace(plan(), atr=1.95), 1), ALL-{"F01", "F08", "F10"})
        m["high"], m["low"], m["open"], m["close"] = 101.25, 99., 100., 100.
        for peak, end, passes in ((100., 100., False), (101.15, 100.30, True),
                                  (101.15, 100.29, False)):
            # At the boundary the net move is 0.30 over a path of 2.00.
            m["close"][I-2:I] = peak, end
            self.assertEqual(gates(m, I, plan(), 1), ALL if passes else ALL-{"F02", "F08", "F10"})

    def test_true_range_includes_prior_close_and_candle_range_is_strict(self):
        m = bars()
        # The last 14 ranges equal 3, the preceding 60 equal 2.
        m["high"][I-14:I] += 1.
        self.assertEqual(gates(m, I, plan(), 1), ALL-{"F04"})
        m["high"][I-1] -= .01
        self.assertEqual(gates(m, I, plan(), 1), ALL)
        # Shift the last bar upward, preserving its width but creating a gap.
        for field in ("low", "high", "open", "close"):
            m[field][I-1] += 1.
        self.assertEqual(gates(m, I, plan(), 1), ALL-{"F03", "F09", "F10"})

    def test_activity_median_excludes_signal_candle(self):
        m = bars()
        m["tick_volume"][I-31:I-16] = 70
        m["tick_volume"][I-16:I-1] = 130
        self.assertEqual(gates(m, I, plan(), 1), ALL)
        m["tick_volume"][I-1] = 99
        self.assertEqual(gates(m, I, plan(), 1), ALL-{"F05"})

    def test_directional_distance_uses_prior_25_closes(self):
        for side in (1, -1):
            m = bars(side)
            m["close"] = m["open"] = 100.
            m["low"], m["high"] = 99., 101.
            for distance, passes in ((6., True), (6.01, False), (-6.01, True)):
                last = 100.+side*distance
                m["open"][I-1] = m["close"][I-1] = last
                m["low"][I-1], m["high"][I-1] = last-1., last+1.
                selected = gates(m, I, plan(side=side), side)
                for code in ("F07", "F09", "F10"):
                    self.assertEqual(code in selected, passes)


def replay(policy, *quotes, side=1, atr=2., extra=0, first=0):
    tape = clock((first, 100.), *quotes)
    cls = ShortBook if policy is None else DispatchBook
    kw = {} if policy is None else {"policy": policy}
    b = cls(CASES["L21"], BY_CODE["S06"], set(), set(), lambda _: 1.,
            clock=tape, pre=150, wire=250, extra=extra, **kw)
    step(b, signal=replace(plan(side=side), atr=atr))
    return b


class Dispatch(unittest.TestCase):
    def test_control_matches_existing_s06_and_unchanged_quotes(self):
        for side in (1, -1):
            for change in (0., .05, .11):
                tape = ((100, 100.+change), (350, 100.50))
                old = replay(None, *tape, side=side)
                b = replay("E0", *tape, side=side)
                self.assertEqual((b.requests, b.trace), (old.requests, old.trace))
            for policy in POLICIES:
                b = replay(policy, (150, 100.), (151, 100.50), side=side)
                self.assertEqual((len(b.requests), b.entries, b.active[0].refreshed), (1, 1, False))

    def test_tolerance_on_both_sides_for_hard_and_atr_caps(self):
        for policy, cap, atr_cap in (("E0", .10, .08), ("E1", 0., 0.), ("E2", .10, .08),
                                     ("E3", .05, .04), ("E4", .20, .16)):
            for side in (1, -1):
                for atr, bound in ((3., cap), (1.6, atr_cap)):
                    for delta in (bound, bound+.01):
                        with self.subTest(policy=policy, side=side, atr=atr, delta=delta):
                            b = replay(policy, (150, 100.-side*delta), side=side, atr=atr)
                            self.assertEqual(b.entries, int(delta <= bound))

    def test_e2_uses_executable_quote_and_bounds_the_opposite_quote(self):
        for side, same, worse, far in ((1, (100.02, 100.20), (100., 100.21), (100.11, 100.20)),
                                       (-1, (100., 100.18), (99.99, 100.20), (100., 100.09))):
            for quote, expected in ((same, "opened"), (worse, "worse_quote"), (far, "outside_tolerance")):
                b = replay("E2", (150, *quote), side=side)
                self.assertEqual(b.trace[-1]["decision"], expected)
                self.assertEqual(len(b.requests), 2 if expected == "opened" else 1)
            self.assertEqual(replay("E0", (150, *worse), side=side).entries, 1)

    def test_last_visible_quote_at_check_and_at_arrival(self):
        for side in (1, -1):
            for policy in ("E0", "E2", "E3", "E4"):
                tape = ((40, 100.+side*.15), (149, 100.-side*.05))
                ref = replay(policy, *tape, side=side).requests[-1]
                for future in (100.10, 99.90):
                    b = replay(policy, *tape, (151, 100.+side*.30), (400, 100.+side*.40),
                               (401, future), side=side)
                    old, r = b.requests
                    self.assertEqual((r["decision_ms"], r["send_ms"], r["arrival_ms"]), (150, 150, 400))
                    self.assertEqual((old["status"], r["status"]), ("quote_changed", "filled"))
                    self.assertNotEqual(old["lots"], r["lots"])
                    for field in ("quote", "lots", "stop", "target", "planned_pct"):
                        self.assertEqual(r[field], ref[field])
                    self.assertAlmostEqual(r["fill_quote"], old["quote"]+side*.40)
                    self.assertEqual(b.active[0].lots, r["lots"])

    def test_extra_check_cancels_once_and_restores_primary_delay(self):
        for policy in ("E0", "E2", "E3", "E4"):
            for ms, filled in ((250, False), (251, True)):
                b = replay(policy, (100, 99.95), (ms, 99.94), extra=100)
                self.assertEqual((len(b.requests), b.entries, b.pre), (2, int(filled), 150))
                self.assertEqual(b.requests[-1]["status"], "filled" if filled else "quote_changed")
                self.assertEqual(b.requests[-1]["send_ms"], 250)

    def test_refresh_respects_ten_second_boundary_and_never_reprices_additions(self):
        for policy in ("E0", "E2", "E3", "E4"):
            for first in (9699, 9700):
                b = replay(policy, (first+100, 99.95), first=first, extra=150)
                self.assertEqual(b.requests[-1]["status"], "filled" if first == 9699 else "late")
            b = replay(policy, (60000, 103.), (60150, 102.95))
            step(b, 1, plan(103.))
            self.assertEqual((b.entries, len(b.requests)), (1, 2))
            self.assertEqual(b.requests[-1]["status"], "quote_changed")
            self.assertFalse(b.requests[-1]["refresh"])


if __name__ == "__main__":
    unittest.main()
