"""Adverse jump boundaries on synthetic long and short XAUUSD-STDc books."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_exposure4_gaps import classify, event, gap, summarize


def fixture(side,equity=100.,minute=120):
    # The $5,000 bid yields a $100 adverse move for one ounce at 2%.
    bid,ask = 5000.,5000.22
    quote,mark = (ask,bid) if side>0 else (bid,ask)
    tickets = (gap.Holding(60,quote+side*.1,.4,mark-side*5),
               gap.Holding(120,quote+side*.1,.6,mark-side*30))
    return gap.Snapshot(minute,bid,ask,side,tickets,equity+.49,equity,quote/500,.1,.07)


class ExposureJumps(unittest.TestCase):
    def test_threshold_includes_equal_margin_and_zero(self):
        for side in (1,-1):
            margin = fixture(side).margin
            for mark,expected in ((margin*.20+.01,"above"),(margin*.20,"margin_only"),
                                  (.01,"margin_only"),(0.,"nonpositive"),(-1.,"nonpositive")):
                stressed = event("X",200,fixture(side,equity=100.+mark))
                self.assertEqual(stressed["flag"],expected)
                self.assertAlmostEqual(stressed["uncapped_mark"],mark)
                self.assertAlmostEqual(stressed["lost_usd"],100.)
        with self.assertRaises(ValueError):
            classify(0.,0.)

    def test_uncapped_deficit_and_independent_scenarios(self):
        for side in (1,-1):
            view = fixture(side,80.)
            results = [event("X",bp,view) for bp in gap.BPS]
            self.assertEqual([t["crossed"] for t in results],[1,2,2])
            self.assertEqual([t["flag"] for t in results],["above","above","nonpositive"])
            self.assertAlmostEqual(results[-1]["lost_pct"],125.)
            self.assertAlmostEqual(results[-1]["uncapped_mark"],-20.)
            self.assertEqual(view.equity,80.)

    def test_count_minutes_and_days_without_counting_tickets_twice(self):
        views = [fixture(1,101.),fixture(1,100.,180),fixture(-1,99.,86400+120),
                 fixture(-1,103.,86400+180)]
        row,detail,incidents = summarize("X",200,views,7)
        self.assertEqual((row["held_minutes"],row["held_days"]),(4,2))
        self.assertEqual((row["margin_warning"],row["margin_days"],row["margin_only"]),(3,2,1))
        self.assertEqual((row["nonpositive"],row["nonpositive_days"]),(2,2))
        self.assertEqual(len(incidents),3)
        self.assertEqual(len(detail),3)

    def test_zero_gap_reconciles_costs_and_spread(self):
        for side in (1,-1):
            at = fixture(side)
            self.assertAlmostEqual(event("X",0,at)["lost_usd"],0.)
            with self.assertRaises(ValueError):
                event("X",0,replace(at,equity=at.cash))


if __name__=="__main__":
    unittest.main()
