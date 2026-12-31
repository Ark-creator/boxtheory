"""Paired timing aggregation and archived-control checks for B02/B18 refinements."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_frontier_quotes import summarize,prior,verify,BASE


class FrontierQuoteTests(unittest.TestCase):
    def test_pairwise_medians(self):
        codes = ("W6","B02","B18","new")
        rows = [dict(code=c,scenario=s,sample=i,trades=3,dd_pct=2-(i%2==0 and c=="new"),net=i-13+j)
                for s in ("jitter","extra","omit") for j,c in enumerate(codes)
                for i in range(15 if s=="omit" else prior.COUNT)]
        table = summarize(rows,codes)
        for r in table:
            if r["code"]=="new":
                self.assertEqual(r["median_delta_b18"],1)
                self.assertEqual(r["median_delta_b02"],2)
                self.assertEqual(r["ahead_b02"],r["runs"])
                self.assertEqual(r["joint_b02"],(r["runs"]+1)//2)
                self.assertEqual(r["joint_b18"],(r["runs"]+1)//2)
            if r["code"]=="B02":
                self.assertEqual(r["tied_b02"],r["runs"])
                self.assertEqual(r["behind_b18"],r["runs"])
                self.assertEqual(r["joint_b18"],0)
        rows[-1]["sample"] += 1
        with self.assertRaises(ValueError):
            summarize(rows,codes)

    def test_control_comparison(self):
        from unittest.mock import patch
        rows = [dict(code=c,scenario="main",trades=2,net=3,dd_pct=4,buys=1,
                     sells=1,partials=0,pullbacks=0) for c in BASE]
        with patch("m1_frontier_quotes.read",return_value=rows):
            verify("controls",rows,1)
            other = [dict(t) for t in rows]
            other[-1]["net"] += .01
            with self.assertRaises(ValueError):
                verify("controls",other,1)


if __name__=="__main__":
    unittest.main()
