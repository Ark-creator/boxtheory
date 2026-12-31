"""Synthetic bid gap and intraminute quantity checks."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_frontier_gap import Holding, Snapshot, shock, verify, summarize


def sample(side):
    bid,ask = 100.01,100.23
    mark = bid if side>0 else ask
    entry = ask+.10 if side>0 else bid-.10
    tickets = (Holding(60,entry,2.,mark-side*.50),Holding(120,entry,1.,mark-side*1.50))
    return Snapshot(120,bid,ask,side,tickets,1000.,1000.-.49*3.,
                    3.*(entry-side*.10)/500,.10,.07)


class Gaps(unittest.TestCase):
    def test_open_quantity_both_sides_and_cent_rounding(self):
        for side in (1,-1):
            at = sample(side)
            before = shock(at,0)
            self.assertAlmostEqual(before["lost_usd"],0)
            self.assertAlmostEqual(before["remaining_pnl"],-1.47)
            r = shock(at,100)
            # One percent of 100.01 is 1.0001, rounded adversely to 1.01.
            self.assertAlmostEqual(r["lost_usd"],3.03)
            self.assertAlmostEqual(r["post_equity"],995.50)
            self.assertAlmostEqual(r["lost_pct"],303./998.53)
            self.assertEqual(r["crossed"],1)
            self.assertEqual(shock(at,200)["crossed"],2)

    def test_opening_exit_excluded_intrabar_exit_and_partial_included(self):
        at = sample(1)
        first = replace(at,minute=60,holdings=(replace(at.holdings[0],lots=3.),))
        ledger = [dict(opened=60,closed=180,cut_at=120,remaining=2.,lots=3.),
                  dict(opened=120,closed=120,cut_at=None,remaining=1.,lots=1.)]
        verify(ledger,{60:first,120:at},{60:0,120:1})
        for states,indices in (({60:first},{60:0,120:1}),({60:first,120:at},{60:1,120:1}),
                               ({60:first,120:at},{60:0,120:0})):
            with self.assertRaises(ValueError):
                verify(ledger,states,indices)

    def test_negative_equity_is_reported_without_clamping(self):
        at = replace(sample(-1),cash=4.,equity=4.-1.47)
        r,examples = summarize("test",200,[at],2)
        self.assertLess(r["min_equity"],0)
        self.assertEqual((r["nonpositive"],r["margin_warning"]),(1,1))
        self.assertTrue(all(t["lost_pct"]>100 for t in examples))


if __name__=="__main__":
    unittest.main()
