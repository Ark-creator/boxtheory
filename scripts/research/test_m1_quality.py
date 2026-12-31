"""Synthetic and structural tests for the Round 19 entry/payoff study."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_quality import (confirmation, room, run, rank, CONTROL, configurations, screened)
from m1_setups import Setup
from test_m1_managed import replay, BUY, SELL


def example(plan=BUY, cap=2., use_room=False, path=None, **options):
    def bridge(m, plans, rules, a, b, ledger, **kwargs):
        result, rows = run(m, plans, a, b, cap, use_room, **kwargs)
        ledger.extend(rows)
        return result
    return replay(path or [(100, 112 if plan.side == 1 else 88)], {1:plan}, engine=bridge, **options)


class QualityTest(unittest.TestCase):
    def test_quarter_close_and_half_atr_are_directional(self):
        self.assertTrue(confirmation(1, 1, 4, 0, 3, 4, "close+body"))
        self.assertTrue(confirmation(-1, 3, 4, 0, 1, 4, "close+body"))
        self.assertFalse(confirmation(1, 0, 4, 0, 2.99, 4, "close"))
        self.assertFalse(confirmation(-1, 4, 4, 0, 1.01, 4, "close"))
        self.assertFalse(confirmation(1, 1.01, 4, 0, 3, 4, "body"))
        self.assertFalse(confirmation(-1, 3, 4, 0, 3.5, 1, "body"))

    def test_room_checks_net_and_costs_once(self):
        # A 2.00 stop costs 2.27 net and needs a 3.675 gross target.
        for side in (-1, 1):
            self.assertTrue(room(side, 100, 100-side*2, 100+side*3.68))
            self.assertFalse(room(side, 100, 100-side*2, 100+side*3.67))

    def test_distant_target_cannot_bypass_room_test(self):
        # A 2.00 stop reaches 1.5 net on the full 2R quote bracket.
        # An obstacle reducing the target to 3.50 makes it fail for every cap.
        plan = Setup(1, 1, 98.2, 103.75, 100, 100)
        for cap in (2, 2.5, 3):
            r, rows = example(plan, cap, True)
            self.assertEqual(r["skipped"], {"room": 1})
            self.assertEqual(rows, [])
            _, (row,) = example(plan, cap, False)
            self.assertAlmostEqual(row["tp"], 103.70)

    def test_room_checked_before_raising_cap_and_under_stress(self):
        # Same eligibility despite the extra costs charged at execution.
        for cap in (2, 2.5, 3):
            r, (t,) = example(Setup(1, 1, 98.2, 0, 100, 100), cap, True, cost=2)
            self.assertEqual(r["wins"], 1)
            self.assertAlmostEqual(t["tp"], 100.2 + cap * 2)

    def test_cap_change_keeps_original_lots_and_stop(self):
        for plan in (BUY, SELL):
            rows = [example(plan, cap)[1][0] for cap in (2, 2.5, 3)]
            self.assertGreater(rows[-1]["usd"], rows[0]["usd"])
            self.assertEqual(len({(t["entry"], t["lots"], t["sl"]) for t in rows}), 1)

    def test_invalid_brackets_cannot_create_new_entries(self):
        r, rows = example(Setup(1, 2, 99.99, 0, 100, 100), 3, True)
        self.assertFalse(rows)
        self.assertEqual(r["skipped"], {"spread":1})

    def test_filter_sets_are_nested(self):
        f = SimpleNamespace(o=[1, 0], hi=[4, 4], lo=[0, 0], c=[3, 2], atr=[4, 4])
        e = SimpleNamespace(f=f, base={2:BUY, 3:BUY}, idx={2:0,3:1})
        self.assertEqual(screened(e, "close+body"), {2:BUY})
        self.assertEqual(screened(e, "none"), e.base)
        self.assertEqual(len(set(configurations())), 24)

    def test_freeze_excludes_too_few_and_prioritizes_qualified(self):
        def case(net, win, trades):
            return {key: dict(closed=trades, buys=trades//2, sells=trades//2,
                              mean_win=win, equity_drawdown_pct=2, net_usd=net)
                    for key in ("base", "wide", "stress")}
        pool = {CONTROL: case(2,1,50), "few":case(100,5,30),
                "smaller":case(12,.95,80), "valid":case(4,1.20,60)}
        self.assertEqual(rank(pool)[0], "valid")
        del pool["valid"]
        self.assertEqual(rank(pool)[0], "smaller")
        self.assertFalse(rank(pool)[1]["smaller"]["qualifies"])


if __name__ == "__main__":
    unittest.main()
