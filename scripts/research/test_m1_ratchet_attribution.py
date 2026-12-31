"""Offline checks of the same-ticket original stop alternative."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_history_extension import DTYPE
from m1_ratchet_attribution import attribute, original_exit, stamp
from test_m1_adds_rules import OPEN


def bars(start=OPEN):
    m = np.zeros(65, dtype=DTYPE)
    m["time"] = start+60*np.arange(len(m))
    m["open"], m["low"], m["high"], m["close"] = 100., 99., 101., 100.
    return m


def long(start=OPEN, **opts):
    row = dict(model="P11", entry_rule="E0", code="P11-E0-T2", trail="T2",
               opened=stamp(start), closed=stamp(start+120), added=False, side=1,
               entry=100.32, original_sl=98., sl=100.49, tp=105., lots=1.,
               reason="stop", exit=100.39, usd=0., partial_usd=0., partial_lots=0.)
    row.update(opts)
    return row


class StopEffects(unittest.TestCase):
    def test_entry_bar_tie_and_sell_ask_extrema(self):
        m = bars()
        m["low"][0], m["high"][0] = 97., 106.
        alt = original_exit(m, long())
        self.assertEqual((alt["untrailed_closed"], alt["untrailed_reason"]), (stamp(OPEN), "tie_stop"))
        self.assertAlmostEqual(alt["untrailed_usd"], -2.49)
        m = bars()
        m["low"][0:2] = 95.79, 95.78
        alt = original_exit(m, long(side=-1, entry=99.90, original_sl=103., tp=96., lots=2.))
        self.assertEqual((alt["untrailed_closed"], alt["untrailed_reason"]), (stamp(OPEN+60), "target"))
        self.assertAlmostEqual(alt["untrailed_usd"], 7.46)

    def test_time_cutoffs_precede_extremes_and_follow_opening_gaps(self):
        for start, n in ((OPEN, 60), (OPEN+9*3600+59*60, 31)):
            m = bars(start)
            m["low"][n], m["high"][n] = 96., 106.
            alt = original_exit(m, long(start))
            self.assertEqual((alt["untrailed_closed"], alt["untrailed_reason"]), (stamp(start+n*60), "time"))
            self.assertAlmostEqual(alt["untrailed_usd"], -.49)
            m["open"][n] = 97.
            alt = original_exit(m, long(start))
            self.assertEqual(alt["untrailed_reason"], "stop")
            self.assertAlmostEqual(alt["untrailed_exit"], 96.90)

    def test_helped_missed_target_and_unchanged_gap_include_empty_cells(self):
        m = bars()
        for n in (0, 10, 20):
            m["open"][n+1:n+3], m["high"][n+1:n+3] = 103., 104.
        m["low"][3], m["high"][13], m["open"][22], m["low"][22] = 97., 106., 97.40, 97.
        orders = [long(), long(OPEN+600), long(OPEN+1200, exit=97.30, usd=-3.09)]
        effects, groups = attribute(m, orders)
        self.assertEqual(len(groups), 60)
        self.assertEqual([t["outcome"] for t in effects], ["helped", "hurt", "unchanged"])
        g = next(t for t in groups if t["code"] == "P11-E0-T2")
        self.assertEqual((g["moved"], g["stop_exits"], g["rescued_from_loss"], g["missed_target"]),
                         (3, 3, 1, 1))
        self.assertAlmostEqual(g["direct_change_usd"], 2.49-4.51)

    def test_unmoved_tickets_are_verified_and_gaps_fail_closed(self):
        m = bars()
        m["low"][2] = 97.
        t = long(trail="T0", code="P11-E0-T0", sl=98., exit=97.90, usd=-2.49)
        self.assertFalse(attribute(m, [t])[0])
        with self.assertRaisesRegex(ValueError, "Original exit mismatch"):
            attribute(m, [dict(t, closed=stamp(OPEN+180))])
        with self.assertRaisesRegex(ValueError, "Missing M1"):
            attribute(np.delete(m, 1), [t])


if __name__ == "__main__":
    unittest.main()
