"""Synthetic pause and stop checks. No quote files needed."""
from pathlib import Path
import unittest
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from m1_frontier import Features,pace
from m1_frontier_protect import Protected
from test_m1_frontier import OPEN, CASES, bar
from test_m1_ratchet_rules import quote


def position(rule,side=1,price=100.):
    features = {OPEN:Features("trend",1.,"original",2.,side)}
    b = Protected("U01",features,CASES["U01"],pace.S06,set(),{OPEN},lambda t:2.,rule=rule)
    bar(b,bid=price,side=side)
    return b,b.active[0]


class ExitPolicy(unittest.TestCase):
    def test_cover_once_from_both_sides(self):
        for side in (1,-1):
            for rule,r in (("C",1),("D",1.5),("E",2)):
                b,p = position(rule,side)
                quote(b,p,1,r*p.risk-.01)
                self.assertEqual(p.stop,p.original_sl)
                quote(b,p,2,r*p.risk)
                self.assertAlmostEqual(side*(p.stop-p.entry),b.fee+b.slip)
                quote(b,p,3,(r+.2)*p.risk)
                self.assertEqual(b.trail_updates,1)
                quote(b,p,4,b.slip+b.fee)
                self.assertEqual(b.ledger[0]["usd"],0.)

    def test_gap_moves_past_protected_stop(self):
        for side in (1,-1):
            b,p = position("C",side)
            quote(b,p,1,1.1*p.risk)
            quote(b,p,2,-1.2*p.risk)
            self.assertLess(b.balance,b.initial-p.planned)

    def test_trail_raises_protection_without_relaxing(self):
        for side in (1,-1):
            b,p = position("F",side)
            quote(b,p,1,1.5*p.risk)
            prior = p.stop
            self.assertGreater(side*(prior-p.entry),b.slip+b.fee)
            quote(b,p,2,2*p.risk)
            now = p.stop
            self.assertGreater(side*(now-prior),0)
            quote(b,p,3,1.8*p.risk)
            self.assertEqual(p.stop,now)

    def test_realized_balance_and_reset(self):
        for gain,paused in ((6.,("A",)),(8.,("A","B")),(11.,("A","B",""))):
            for rule in ("A","B",""):
                b,p = position(rule,price=5999.80)
                self.assertEqual(p.lots,1.)
                quote(b,p,1,gain+b.slip+b.fee)
                self.assertFalse(b.day_pause)
                quote(b,p,60,gain+b.slip+b.fee)
                self.assertAlmostEqual(b.balance,1000+gain)
                self.assertEqual(b.day_pause,rule in paused)
                b.step(OPEN+86400,100.,100.2,None,100.,low=100.,high=100.)
                self.assertFalse(b.day_pause)


if __name__=="__main__":
    unittest.main()
