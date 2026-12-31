"""Deterministic checks of sizing, stops and fill order in the offline frequency experiment."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_frequency import run
from m1_setups import Setup
from test_m1_managed import replay, BUY, SELL


def example(path, plan=BUY, **params):
    params.setdefault("limit", "budget")
    return replay(path, {1: plan}, engine=run, **params)


class FrequencyTest(unittest.TestCase):
    def test_multiplier_and_tight_cap(self):
        for plan, low in [(BUY, 95), (SELL, 105)]:
            test = [(100, low)]
            _, (small,) = example(test, plan, scale=1)
            _, (large,) = example(test, plan)
            self.assertAlmostEqual(large["lots"], small["lots"] * 10)
            self.assertAlmostEqual(large["friction"], small["friction"] * 10)
            self.assertAlmostEqual(large["cap"], 6)
            self.assertAlmostEqual(large["usd"], -large["planned"])
            self.assertLessEqual(large["planned"], 6 + 1.e-9)
            self.assertLessEqual(6 - large["planned"], .01 * large["lots"] + 1.e-9)

    def test_margin_limit_and_min_distance(self):
        r, rows = example([(100, 96)], limit="margin")
        self.assertFalse(rows)
        self.assertEqual(r["skipped"], {"cap_distance": 1})
        setup = Setup(1, 3, 3994, 0, 4000, 100)
        _, (p,) = example([(4000, 3990)], setup, limit="margin")
        self.assertAlmostEqual(p["cap"], .6 * p["lots"] * 4000.2 / 500)
        self.assertLessEqual(p["planned"], p["cap"])
        self.assertGreater(p["sl"], setup.stop)

    def test_long_and_short_stop_in_profit(self):
        for plan, moves in [(BUY, [(100,), (101,), (100.8, 99)]),
                            (SELL, [(100,), (99,), (99.2, 101)])]:
            for ordered in (False, True):
                path = moves if not ordered else moves[:2] + [(moves[2][0], 100.73 if plan.side == 1 else 99.27)]
                r, (row,) = example(path, plan, ordered=ordered)
                self.assertEqual(r["trail_updates"], 1)
                self.assertGreater(row["usd"], 0)
                self.assertEqual(row["reason"], "stop")
                self.assertAlmostEqual(row["usd"], .26 * row["lots"])
                self.assertEqual(r["protected_wins"], 1)

    def test_never_use_current_bar_high_for_trailing(self):
        r, (t,) = example([(100, 102, 97)])
        self.assertEqual(r["trail_updates"], 0)
        self.assertEqual(t["sl"], t["original_sl"])
        self.assertLess(t["usd"], 0)

    def test_profit_needs_room_for_a_legal_stop(self):
        r, (t,) = example([(100,), (100.67, 97)])
        self.assertEqual(r["trail_updates"], 0)
        self.assertLess(t["usd"], 0)
        r, (t,) = example([(100,), (100.68, 97)])
        self.assertEqual(r["protected_wins"], 1)
        self.assertAlmostEqual(t["usd"], .01 * t["lots"])

    def test_gap_through_profitable_stop_can_exceed_cap(self):
        for ordered in (False, True):
            r, (row,) = example([(100,), (101,), (96,)], ordered=ordered)
            self.assertEqual(r["trailing_exits"], 1)
            self.assertEqual(r["protected_wins"], 0)
            self.assertGreater(row["sl"], row["entry"])
            self.assertAlmostEqual(row["exit"], 95.9)
            self.assertGreater(-row["usd"], row["cap"])
            self.assertEqual(r["cap_breaches"], 1)

    def test_no_trail_and_fixed_size(self):
        r, (p,) = example([(100,), (101, 96)], fixed=True, trail=False)
        self.assertEqual(p["lots"], 2.28)
        self.assertAlmostEqual(p["friction"], .47 * 2.28)
        self.assertEqual(r["trail_updates"], 0)
        self.assertEqual(p["sl"], p["original_sl"])


if __name__ == "__main__":
    unittest.main()
